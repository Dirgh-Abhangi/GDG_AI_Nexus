"""OpenAI-compatible chat client with pool rotation.

Groq, DeepSeek, Cerebras and OpenRouter all speak the same
``POST /chat/completions`` dialect, so one client covers every provider in the
pool and adding another is configuration rather than code.

Failure handling is deliberately asymmetric, because the right reaction differs:

* **429** -- the credential is fine, the bucket is empty. Cool it and move on.
* **401/403** -- the credential is bad. Kill it, or every later request wastes a
  rotation rediscovering that.
* **5xx / network** -- the provider blipped. The credential stays healthy; least-
  recently-used ordering naturally routes the retry elsewhere.
* **400/422** -- *we* built a bad request. Rotating would fail identically on
  every key and empty the pool for nothing, so this raises immediately.
"""

from __future__ import annotations

import asyncio
import json
import logging
import random
import re
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from time import perf_counter
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.config import get_settings
from app.llm.pool import KeyPool, utcnow
from app.llm.types import (
    AllProvidersExhausted,
    ChatResponse,
    LLMError,
    PoolEntry,
    ProviderCallError,
    StructuredOutputError,
    Usage,
)

logger = logging.getLogger(__name__)

Message = dict[str, str]
T = TypeVar("T", bound=BaseModel)

_FENCE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)


@dataclass(slots=True)
class StructuredResponse[ModelT: BaseModel]:
    """A validated object plus the call telemetry that produced it."""

    data: ModelT
    response: ChatResponse
    repairs: int = 0


def _parse_retry_after(headers: httpx.Headers) -> float | None:
    """``Retry-After`` is either a delay in seconds or an HTTP date."""
    raw = headers.get("retry-after")
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError:
        pass
    try:
        delta = (parsedate_to_datetime(raw) - utcnow()).total_seconds()
        return max(0.0, delta)
    except (TypeError, ValueError):
        return None


def extract_json(content: str) -> str:
    """Pull a JSON object out of a model response.

    Models wrap JSON in prose or code fences even when asked not to, and a
    perfectly good answer should not be discarded over decoration.
    """
    text = (content or "").strip()
    fenced = _FENCE.search(text)
    if fenced:
        text = fenced.group(1).strip()
    if text.startswith("{") and text.endswith("}"):
        return text
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        return text[start : end + 1]
    return text


def _mentions_json(messages: Sequence[Message]) -> bool:
    return any("json" in (m.get("content") or "").lower() for m in messages)


class LLMClient:
    def __init__(
        self,
        pool: KeyPool,
        *,
        http_client: httpx.AsyncClient | None = None,
        timeout: float | None = None,
        max_rotations: int | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        settings = get_settings()
        self.pool = pool
        self._timeout = timeout if timeout is not None else settings.request_timeout_seconds
        self._max_rotations = (
            max_rotations if max_rotations is not None else settings.max_pool_rotations
        )
        self._sleep = sleep
        self._client = http_client
        self._owns_client = http_client is None

    async def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self._timeout)
        return self._client

    async def aclose(self) -> None:
        if self._client is not None and self._owns_client:
            await self._client.aclose()
            self._client = None

    async def __aenter__(self) -> LLMClient:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.aclose()

    # --- public API ------------------------------------------------------

    async def complete(
        self,
        messages: Sequence[Message],
        *,
        model: str | None = None,
        fast: bool = False,
        temperature: float = 0.2,
        max_tokens: int | None = None,
        json_mode: bool = False,
    ) -> ChatResponse:
        """Run one chat completion, rotating over the pool on failure.

        ``fast=True`` selects each entry's small model -- used for the cheap
        intent/query-rewrite pass rather than the grounded answer.
        """
        payload_messages = list(messages)
        if json_mode and not _mentions_json(payload_messages):
            # OpenAI-compatible JSON mode rejects a request whose messages never
            # mention JSON. Nudging it here keeps that trap out of every prompt.
            payload_messages = self._ensure_json_mention(payload_messages)

        attempts: list[str] = []
        last_error: ProviderCallError | None = None

        for rotation in range(self._max_rotations):
            try:
                entry = self.pool.acquire()
            except AllProvidersExhausted as exc:
                # The pool runs out mid-loop whenever the rotation budget exceeds
                # the pool size -- the common case being every key cooling after a
                # 429. The pool's message is the better one (it knows when a key
                # frees up), but only the client knows which entries this request
                # actually burned, so carry that list across.
                raise AllProvidersExhausted(str(exc), attempts=attempts or exc.attempts) from exc
            attempts.append(entry.entry_id)
            chosen = model or (
                entry.config.resolved_fast_model() if fast else entry.config.resolved_model()
            )
            try:
                response = await self._call(
                    entry,
                    payload_messages,
                    model=chosen,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    json_mode=json_mode,
                )
            except ProviderCallError as exc:
                last_error = exc
                if not await self._handle_failure(entry, exc, rotation):
                    raise LLMError(
                        f"{entry.provider} rejected the request as malformed "
                        f"({exc.status_code}): {exc.message}"
                    ) from exc
                continue

            response.rotations = rotation
            self.pool.report_success(entry, response.usage)
            return response

        raise AllProvidersExhausted(
            f"Gave up after {self._max_rotations} attempts across the pool. "
            f"Last failure: {last_error}",
            attempts=attempts,
        )

    async def complete_json(
        self,
        messages: Sequence[Message],
        schema: type[T],
        *,
        model: str | None = None,
        fast: bool = False,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        max_repairs: int = 1,
    ) -> StructuredResponse[T]:
        """Complete and validate against ``schema``.

        Strict ``json_schema`` support varies by model even where ``json_object``
        works, so correctness comes from validating here and handing the model its
        own validation errors to repair -- not from trusting the provider.
        """
        conversation = list(messages)
        last_raw = ""

        for repair in range(max_repairs + 1):
            response = await self.complete(
                conversation,
                model=model,
                fast=fast,
                temperature=temperature,
                max_tokens=max_tokens,
                json_mode=True,
            )
            last_raw = response.content
            candidate = extract_json(response.content)
            try:
                return StructuredResponse(
                    data=schema.model_validate_json(candidate),
                    response=response,
                    repairs=repair,
                )
            except ValidationError as exc:
                if repair >= max_repairs:
                    raise StructuredOutputError(
                        f"Model did not return valid {schema.__name__} after "
                        f"{max_repairs + 1} attempts: {exc.errors()[:3]}",
                        raw=last_raw,
                    ) from exc
                logger.warning(
                    "structured output failed validation, repairing (attempt %d)", repair + 1
                )
                conversation = [
                    *conversation,
                    {"role": "assistant", "content": response.content},
                    {"role": "user", "content": self._repair_prompt(schema, exc)},
                ]

        raise StructuredOutputError("unreachable", raw=last_raw)  # pragma: no cover

    # --- internals -------------------------------------------------------

    @staticmethod
    def _ensure_json_mention(messages: list[Message]) -> list[Message]:
        note = "Respond with a single valid JSON object and nothing else."
        messages = [dict(m) for m in messages]
        for message in messages:
            if message.get("role") == "system":
                message["content"] = f"{message.get('content', '')}\n\n{note}".strip()
                return messages
        return [{"role": "system", "content": note}, *messages]

    @staticmethod
    def _repair_prompt(schema: type[BaseModel], exc: ValidationError) -> str:
        problems = "\n".join(
            f"- field '{'.'.join(str(p) for p in err['loc'])}': {err['msg']}"
            for err in exc.errors()[:6]
        )
        return (
            "That response did not match the required JSON schema.\n"
            f"{problems}\n\n"
            "Required schema:\n"
            f"{json.dumps(schema.model_json_schema(), indent=2)}\n\n"
            "Reply with corrected JSON only. No prose, no code fences."
        )

    async def _handle_failure(
        self, entry: PoolEntry, exc: ProviderCallError, rotation: int
    ) -> bool:
        """Update pool health. Returns False when rotating cannot possibly help."""
        match exc.kind:
            case "rate_limit":
                self.pool.report_rate_limited(entry, exc.retry_after)
            case "auth":
                self.pool.report_auth_error(entry, exc.message)
            case "bad_request":
                self.pool.report_error(entry, exc.message)
                return False
            case _:
                # Provider-side blip. The credential is not at fault, so it stays
                # healthy; least-recently-used ordering sends the retry elsewhere.
                self.pool.report_error(entry, exc.message)
                await self._sleep(min(0.5 * (2**rotation), 4.0) + random.uniform(0, 0.25))
        return True

    async def _call(
        self,
        entry: PoolEntry,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float,
        max_tokens: int | None,
        json_mode: bool,
    ) -> ChatResponse:
        url = f"{entry.config.resolved_base_url()}/chat/completions"
        payload: dict[str, Any] = {
            "model": model,
            "messages": list(messages),
            "temperature": temperature,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        effort = entry.config.resolved_reasoning_effort(model)
        if effort:
            payload["reasoning_effort"] = effort

        client = await self._http()
        started = perf_counter()
        try:
            http_response = await client.post(
                url,
                json=payload,
                headers={
                    "Authorization": f"Bearer {entry.config.api_key}",
                    "Content-Type": "application/json",
                },
                timeout=self._timeout,
            )
        except httpx.TimeoutException as exc:
            raise ProviderCallError(
                kind="network", message=f"timeout after {self._timeout}s"
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderCallError(kind="network", message=str(exc)) from exc

        latency_ms = int((perf_counter() - started) * 1000)

        if http_response.status_code >= 400:
            raise self._classify(http_response)

        try:
            body = http_response.json()
            choice = body["choices"][0]
            content = choice["message"]["content"] or ""
        except (ValueError, KeyError, IndexError) as exc:
            raise ProviderCallError(
                kind="server",
                message=f"unreadable response body: {exc}",
                status_code=http_response.status_code,
            ) from exc

        return ChatResponse(
            content=content,
            usage=Usage.from_payload(body.get("usage")),
            model=body.get("model", model),
            provider=entry.provider,
            entry_id=entry.entry_id,
            latency_ms=latency_ms,
            finish_reason=choice.get("finish_reason"),
        )

    @staticmethod
    def _classify(response: httpx.Response) -> ProviderCallError:
        status = response.status_code
        try:
            body = response.json()
            message = body.get("error", {}).get("message") or response.text[:300]
        except ValueError:
            message = response.text[:300]

        if status == 429:
            return ProviderCallError(
                kind="rate_limit",
                message=message,
                retry_after=_parse_retry_after(response.headers),
                status_code=status,
            )
        if status in (401, 403):
            return ProviderCallError(kind="auth", message=message, status_code=status)
        if status in (400, 404, 422):
            return ProviderCallError(kind="bad_request", message=message, status_code=status)
        return ProviderCallError(kind="server", message=message, status_code=status)


_client: LLMClient | None = None


def get_client() -> LLMClient:
    """Process-wide client. The pool's health is per-process, converging through
    the shared health table rather than through cross-process coordination."""
    global _client
    if _client is None:
        from app.llm.health_store import DbHealthStore

        _client = LLMClient(KeyPool.from_settings(store=DbHealthStore()))
    return _client
