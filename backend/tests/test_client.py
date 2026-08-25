"""Tests for the OpenAI-compatible LLM client and its pool-rotation behaviour.

No network is ever touched: every ``httpx.AsyncClient`` here is built on an
``httpx.MockTransport`` that replays a scripted queue of responses and records
what was actually sent. No real time passes either -- the pool's clock is a
fake, and the client's ``sleep`` is an injected no-op that just records the
delay it was asked for.

The failure-handling matrix (see the module docstring on
``app.llm.client``) is the point of this file: 429 cools without killing,
401/403 kills, 5xx/network blips leave the credential alone, and 400/422 must
never rotate at all since it would fail identically everywhere.
"""

from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass
from email.utils import format_datetime
from typing import Any

import httpx
import pytest
from pydantic import BaseModel

from app.config import PoolEntryConfig
from app.llm.client import LLMClient, _parse_retry_after, extract_json
from app.llm.pool import KeyPool, NullHealthStore
from app.llm.types import (
    AllProvidersExhausted,
    EntryStatus,
    LLMError,
    StructuredOutputError,
)

# --- fixtures / helpers ------------------------------------------------------


class FakeClock:
    """A controllable clock so cooldown math is exact instead of timing-sensitive."""

    def __init__(self, start: dt.datetime | None = None) -> None:
        self.now = start or dt.datetime(2026, 1, 1, tzinfo=dt.UTC)

    def __call__(self) -> dt.datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += dt.timedelta(seconds=seconds)


@dataclass
class RecordedCall:
    url: str
    method: str
    authorization: str | None
    body: dict[str, Any]


class ScriptedTransport:
    """Replays a queued sequence of ``httpx.Response``s (or exceptions to raise)
    and records every request actually made, so tests can assert on what was
    sent as well as what came back."""

    def __init__(self, responses: list[httpx.Response | BaseException]) -> None:
        self._responses = list(responses)
        self.calls: list[RecordedCall] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode()) if request.content else {}
        self.calls.append(
            RecordedCall(
                url=str(request.url),
                method=request.method,
                authorization=request.headers.get("authorization"),
                body=body,
            )
        )
        if not self._responses:
            raise AssertionError("ScriptedTransport ran out of queued responses")
        item = self._responses.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handler)


def chat_body(
    content: str = "pong",
    model: str = "llama-3.3-70b-versatile",
    prompt_tokens: int = 10,
    completion_tokens: int = 5,
    finish_reason: str = "stop",
) -> dict[str, Any]:
    """An OpenAI-shaped success body."""
    return {
        "id": "chatcmpl-test",
        "object": "chat.completion",
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": finish_reason,
            }
        ],
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
        },
    }


def ok(**kwargs: Any) -> httpx.Response:
    return httpx.Response(200, json=chat_body(**kwargs))


def error_response(
    status: int, message: str = "boom", headers: dict[str, str] | None = None
) -> httpx.Response:
    return httpx.Response(status, json={"error": {"message": message}}, headers=headers or {})


def make_config(
    key: str = "sk-test-aaaa1111",
    provider: str = "groq",
    account: str = "acct-a",
    model: str = "big-model",
    fast_model: str = "small-model",
    base_url: str | None = None,
) -> PoolEntryConfig:
    return PoolEntryConfig(
        provider=provider,
        api_key=key,
        account_label=account,
        model=model,
        fast_model=fast_model,
        base_url=base_url,
    )


def make_pool(
    configs: list[PoolEntryConfig],
    *,
    clock: FakeClock | None = None,
    default_cooldown: float = 60.0,
) -> KeyPool:
    return KeyPool(
        configs,
        store=NullHealthStore(),
        clock=clock or FakeClock(),
        default_cooldown=default_cooldown,
    )


def two_entries() -> tuple[PoolEntryConfig, PoolEntryConfig]:
    """Two distinct credentials, for tests that rotate from one to the other."""
    return (
        make_config(key="sk-aaaa1111", account="a"),
        make_config(key="sk-bbbb2222", account="b"),
    )


def make_sleep():
    """An injected sleep that never actually sleeps, and records every delay."""
    calls: list[float] = []

    async def sleep(delay: float) -> None:
        calls.append(delay)

    sleep.calls = calls  # type: ignore[attr-defined]
    return sleep


def make_client(
    pool: KeyPool,
    transport: ScriptedTransport,
    *,
    max_rotations: int,
    sleep=None,
) -> LLMClient:
    http_client = httpx.AsyncClient(transport=transport.transport())
    return LLMClient(
        pool,
        http_client=http_client,
        max_rotations=max_rotations,
        sleep=sleep or make_sleep(),
    )


class Person(BaseModel):
    name: str
    age: int


MESSAGES = [{"role": "user", "content": "hello there"}]


# --- happy path ---------------------------------------------------------------


async def test_success_returns_chat_response_fields():
    """The basic contract: content, model, provider, entry id, rotation count
    and a non-negative latency all come back on the first try."""
    cfg = make_config()
    pool = make_pool([cfg])
    transport = ScriptedTransport([ok(content="pong", model="big-model")])
    client = make_client(pool, transport, max_rotations=1)

    response = await client.complete(MESSAGES)

    assert response.content == "pong"
    assert response.model == "big-model"
    assert response.provider == "groq"
    assert response.entry_id == cfg.entry_id
    assert response.rotations == 0
    assert response.latency_ms >= 0


async def test_usage_parsed_and_pool_entry_accumulates():
    """Token counters on the pool entry are how the dashboard attributes spend
    back to a credential -- they must actually accumulate."""
    cfg = make_config()
    pool = make_pool([cfg])
    transport = ScriptedTransport([ok(prompt_tokens=7, completion_tokens=3)])
    client = make_client(pool, transport, max_rotations=1)

    response = await client.complete(MESSAGES)

    assert response.usage.prompt_tokens == 7
    assert response.usage.completion_tokens == 3
    entry = pool.get(cfg.entry_id)
    assert entry.prompt_tokens == 7
    assert entry.completion_tokens == 3
    assert entry.success_count == 1


async def test_request_hits_correct_url_and_auth_header():
    """The request must go to ``{base_url}/chat/completions`` bearing the
    entry's own key, with a trailing slash on base_url stripped, not doubled."""
    cfg = make_config(key="sk-distinct-key-9999", base_url="https://custom.example.com/v1/")
    pool = make_pool([cfg])
    transport = ScriptedTransport([ok()])
    client = make_client(pool, transport, max_rotations=1)

    await client.complete(MESSAGES)

    call = transport.calls[0]
    assert call.url == "https://custom.example.com/v1/chat/completions"
    assert call.authorization == "Bearer sk-distinct-key-9999"
    assert call.body["model"] == "big-model"


async def test_model_selection_default_fast_and_explicit_override():
    """Default picks the answer model, fast=True picks the fast model, and an
    explicit model= argument overrides both."""
    cfg = make_config(model="answer-model", fast_model="fast-model")
    pool = make_pool([cfg])
    transport = ScriptedTransport([ok(), ok(), ok()])
    client = make_client(pool, transport, max_rotations=1)

    await client.complete(MESSAGES)
    await client.complete(MESSAGES, fast=True)
    await client.complete(MESSAGES, fast=True, model="explicit-model")

    assert transport.calls[0].body["model"] == "answer-model"
    assert transport.calls[1].body["model"] == "fast-model"
    assert transport.calls[2].body["model"] == "explicit-model"


async def test_max_tokens_omitted_when_none_included_when_given():
    """``max_tokens=None`` must omit the key entirely rather than send a
    literal null, which some OpenAI-compatible providers reject."""
    cfg = make_config()
    pool = make_pool([cfg])
    transport = ScriptedTransport([ok(), ok()])
    client = make_client(pool, transport, max_rotations=1)

    await client.complete(MESSAGES, max_tokens=None)
    await client.complete(MESSAGES, max_tokens=256)

    assert "max_tokens" not in transport.calls[0].body
    assert transport.calls[1].body["max_tokens"] == 256


# --- rotation -------------------------------------------------------------


async def test_429_rotates_and_cools_first_entry():
    """A 429 must not kill the credential -- it cools it and moves on."""
    cfg1, cfg2 = two_entries()
    pool = make_pool([cfg1, cfg2])
    transport = ScriptedTransport([error_response(429), ok()])
    client = make_client(pool, transport, max_rotations=2)

    response = await client.complete(MESSAGES)

    assert response.rotations == 1
    assert len(transport.calls) == 2
    assert transport.calls[0].authorization != transport.calls[1].authorization
    assert pool.get(cfg1.entry_id).status is EntryStatus.COOLING


async def test_401_and_403_mark_entry_dead_and_rotate():
    """The credential is bad, not the request -- 401 and 403 must kill the
    entry so later requests stop wasting a rotation rediscovering that."""
    for status in (401, 403):
        cfg1, cfg2 = two_entries()
        pool = make_pool([cfg1, cfg2])
        transport = ScriptedTransport([error_response(status), ok()])
        client = make_client(pool, transport, max_rotations=2)

        response = await client.complete(MESSAGES)

        assert response.rotations == 1
        assert pool.get(cfg1.entry_id).status is EntryStatus.DEAD


async def test_500_rotates_but_keeps_entry_healthy():
    """A provider blip is not evidence the credential is bad -- the first
    entry must remain healthy after a 500, not cool or die."""
    cfg1, cfg2 = two_entries()
    pool = make_pool([cfg1, cfg2])
    transport = ScriptedTransport([error_response(500), ok()])
    client = make_client(pool, transport, max_rotations=2)

    response = await client.complete(MESSAGES)

    assert response.rotations == 1
    entry1 = pool.get(cfg1.entry_id)
    assert entry1.status is EntryStatus.HEALTHY
    assert entry1.error_count == 1


async def test_500_path_sleeps_with_positive_delay():
    cfg1, cfg2 = two_entries()
    pool = make_pool([cfg1, cfg2])
    transport = ScriptedTransport([error_response(500), ok()])
    sleep = make_sleep()
    client = make_client(pool, transport, max_rotations=2, sleep=sleep)

    await client.complete(MESSAGES)

    assert len(sleep.calls) == 1
    assert sleep.calls[0] > 0


async def test_429_path_does_not_sleep():
    """429 cooldown is handled by the pool's clock, not by blocking the caller."""
    cfg1, cfg2 = two_entries()
    pool = make_pool([cfg1, cfg2])
    transport = ScriptedTransport([error_response(429), ok()])
    sleep = make_sleep()
    client = make_client(pool, transport, max_rotations=2, sleep=sleep)

    await client.complete(MESSAGES)

    assert sleep.calls == []


async def test_400_and_422_raise_immediately_single_request():
    """The single most important rotation test: a malformed request would fail
    identically on every key, so it must raise right away instead of burning
    through -- and emptying -- the whole pool."""
    for status in (400, 422):
        cfg1, cfg2 = two_entries()
        pool = make_pool([cfg1, cfg2])
        transport = ScriptedTransport([error_response(status, message="bad request shape")])
        client = make_client(pool, transport, max_rotations=2)

        with pytest.raises(LLMError):
            await client.complete(MESSAGES)

        assert len(transport.calls) == 1, f"status {status} triggered a rotation"


async def test_all_entries_429_raises_all_providers_exhausted():
    cfg1, cfg2 = two_entries()
    pool = make_pool([cfg1, cfg2])
    transport = ScriptedTransport([error_response(429), error_response(429)])
    client = make_client(pool, transport, max_rotations=2)

    with pytest.raises(AllProvidersExhausted) as excinfo:
        await client.complete(MESSAGES)

    assert excinfo.value.attempts == [cfg1.entry_id, cfg2.entry_id]


async def test_attempts_are_preserved_when_max_rotations_exceeds_pool_size():
    """Exhaustion must still report which credentials the request burned.

    When max_rotations exceeds the pool size, every entry can become unavailable
    before the rotation budget is spent -- the common case being all keys cooling
    after a 429. The raise then comes from ``pool.acquire()`` mid-loop rather than
    from the client's own end-of-loop check. Only the client knows which entries
    this particular request tried, so it has to carry that list onto the
    exception; otherwise the dashboard loses attribution in exactly the failure
    it most needs to explain.
    """
    cfg1, cfg2 = two_entries()
    pool = make_pool([cfg1, cfg2])
    transport = ScriptedTransport([error_response(429), error_response(429)])
    # max_rotations (4) exceeds the pool size (2): both entries cool after one
    # attempt each, so the 3rd loop iteration's acquire() call is the one that
    # actually raises.
    client = make_client(pool, transport, max_rotations=4)

    with pytest.raises(AllProvidersExhausted) as excinfo:
        await client.complete(MESSAGES)

    assert excinfo.value.attempts == [cfg1.entry_id, cfg2.entry_id]


async def test_max_rotations_caps_http_requests():
    """A pool bigger than max_rotations, with every entry failing transiently,
    must never make more than max_rotations HTTP requests."""
    configs = [make_config(key=f"sk-key-{i:04d}", account=f"acct-{i}") for i in range(5)]
    pool = make_pool(configs)
    transport = ScriptedTransport([error_response(500), error_response(500), error_response(500)])
    client = make_client(pool, transport, max_rotations=3)

    with pytest.raises(AllProvidersExhausted):
        await client.complete(MESSAGES)

    assert len(transport.calls) == 3


async def test_network_errors_are_transient_and_rotate():
    """Timeouts and connection failures are provider blips, same as a 5xx --
    the entry stays healthy and the request rotates to the next one."""
    for exc in (httpx.TimeoutException("timed out"), httpx.ConnectError("connection refused")):
        cfg1, cfg2 = two_entries()
        pool = make_pool([cfg1, cfg2])
        transport = ScriptedTransport([exc, ok()])
        client = make_client(pool, transport, max_rotations=2)

        response = await client.complete(MESSAGES)

        assert response.rotations == 1
        assert pool.get(cfg1.entry_id).status is EntryStatus.HEALTHY


# --- retry-after ------------------------------------------------------------


async def test_retry_after_numeric_seconds_sets_cooldown():
    cfg1, cfg2 = two_entries()
    clock = FakeClock()
    pool = make_pool([cfg1, cfg2], clock=clock)
    transport = ScriptedTransport([error_response(429, headers={"Retry-After": "30"}), ok()])
    client = make_client(pool, transport, max_rotations=2)

    await client.complete(MESSAGES)

    entry1 = pool.get(cfg1.entry_id)
    assert entry1.cooldown_until == clock.now + dt.timedelta(seconds=30)


def test_parse_retry_after_unit_numeric_and_http_date():
    assert _parse_retry_after(httpx.Headers({"retry-after": "30"})) == 30.0

    future = dt.datetime.now(dt.UTC) + dt.timedelta(seconds=45)
    header = httpx.Headers({"retry-after": format_datetime(future, usegmt=True)})
    delay = _parse_retry_after(header)
    assert delay is not None
    assert 40 <= delay <= 50


def test_parse_retry_after_unit_missing_and_unparseable():
    assert _parse_retry_after(httpx.Headers({})) is None
    assert _parse_retry_after(httpx.Headers({"retry-after": "not-a-date"})) is None


async def test_429_without_usable_retry_after_uses_pool_default():
    """A missing or unparseable Retry-After must fall back to the pool default
    without raising -- the request still has to succeed on the next entry."""
    for headers in ({}, {"Retry-After": "not-a-date"}):
        cfg1, cfg2 = two_entries()
        clock = FakeClock()
        pool = make_pool([cfg1, cfg2], clock=clock, default_cooldown=12.0)
        transport = ScriptedTransport([error_response(429, headers=headers), ok()])
        client = make_client(pool, transport, max_rotations=2)

        response = await client.complete(MESSAGES)

        assert response.rotations == 1
        entry1 = pool.get(cfg1.entry_id)
        assert entry1.cooldown_until == clock.now + dt.timedelta(seconds=12.0)


# --- json mode ----------------------------------------------------------------


async def test_json_mode_sets_response_format():
    cfg = make_config()
    pool = make_pool([cfg])
    transport = ScriptedTransport([ok(content='{"a": 1}')])
    client = make_client(pool, transport, max_rotations=1)

    await client.complete(
        [{"role": "system", "content": "reply in json please"}, *MESSAGES], json_mode=True
    )

    assert transport.calls[0].body["response_format"] == {"type": "json_object"}


async def test_json_mode_injects_json_mention_when_absent():
    """OpenAI-compatible JSON mode rejects requests whose messages never
    mention JSON, so the client must nudge one in rather than let that 400."""
    cfg = make_config()
    pool = make_pool([cfg])
    transport = ScriptedTransport([ok(content='{"a": 1}')])
    client = make_client(pool, transport, max_rotations=1)

    await client.complete(MESSAGES, json_mode=True)

    sent = transport.calls[0].body["messages"]
    assert any("json" in (m.get("content") or "").lower() for m in sent)


async def test_json_mode_no_extra_message_when_already_mentions_json():
    cfg = make_config()
    pool = make_pool([cfg])
    transport = ScriptedTransport([ok(content='{"a": 1}')])
    client = make_client(pool, transport, max_rotations=1)

    messages = [{"role": "system", "content": "Always answer in JSON."}, *MESSAGES]
    await client.complete(messages, json_mode=True)

    sent = transport.calls[0].body["messages"]
    assert len(sent) == len(messages)
    assert sent[0]["content"] == "Always answer in JSON."


# --- structured output --------------------------------------------------------


async def test_complete_json_happy_path():
    cfg = make_config()
    pool = make_pool([cfg])
    transport = ScriptedTransport([ok(content='{"name": "Ada", "age": 30}')])
    client = make_client(pool, transport, max_rotations=1)

    result = await client.complete_json(MESSAGES, Person)

    assert result.data == Person(name="Ada", age=30)
    assert result.repairs == 0


async def test_complete_json_accepts_fenced_content():
    """Models decorate output with code fences even when told not to -- a good
    answer should not be thrown away over formatting."""
    cfg = make_config()
    pool = make_pool([cfg])
    transport = ScriptedTransport([ok(content='```json\n{"name": "Ada", "age": 30}\n```')])
    client = make_client(pool, transport, max_rotations=1)

    result = await client.complete_json(MESSAGES, Person)

    assert result.data == Person(name="Ada", age=30)


async def test_complete_json_accepts_prose_wrapped_content():
    cfg = make_config()
    pool = make_pool([cfg])
    transport = ScriptedTransport(
        [ok(content='Sure! Here you go: {"name": "Ada", "age": 30} Hope that helps.')]
    )
    client = make_client(pool, transport, max_rotations=1)

    result = await client.complete_json(MESSAGES, Person)

    assert result.data == Person(name="Ada", age=30)


async def test_complete_json_repairs_once_and_feeds_error_back():
    """The repair has to actually feed the validation error back -- the second
    request must carry the failed reply plus a description of what was wrong."""
    cfg = make_config()
    pool = make_pool([cfg])
    transport = ScriptedTransport(
        [ok(content="not valid json at all"), ok(content='{"name": "Ada", "age": 30}')]
    )
    client = make_client(pool, transport, max_rotations=1)

    result = await client.complete_json(MESSAGES, Person)

    assert result.data == Person(name="Ada", age=30)
    assert result.repairs == 1
    assert len(transport.calls) == 2

    second_messages = transport.calls[1].body["messages"]
    assert {"role": "assistant", "content": "not valid json at all"} in second_messages
    last = second_messages[-1]
    assert last["role"] == "user"
    assert "did not match the required JSON schema" in last["content"]


async def test_complete_json_raises_after_max_repairs():
    cfg = make_config()
    pool = make_pool([cfg])
    transport = ScriptedTransport([ok(content="still not json"), ok(content="still not json")])
    client = make_client(pool, transport, max_rotations=1)

    with pytest.raises(StructuredOutputError) as excinfo:
        await client.complete_json(MESSAGES, Person, max_repairs=1)

    assert excinfo.value.raw == "still not json"


async def test_complete_json_max_repairs_zero_is_single_attempt():
    cfg = make_config()
    pool = make_pool([cfg])
    transport = ScriptedTransport([ok(content="not json")])
    client = make_client(pool, transport, max_rotations=1)

    with pytest.raises(StructuredOutputError):
        await client.complete_json(MESSAGES, Person, max_repairs=0)

    assert len(transport.calls) == 1


async def test_complete_json_schema_violation_triggers_repair_not_crash():
    """Valid JSON that violates the schema (wrong field type) must trigger the
    repair path, not blow up with an unhandled error."""
    cfg = make_config()
    pool = make_pool([cfg])
    transport = ScriptedTransport(
        [
            ok(content='{"name": "Ada", "age": "not-a-number"}'),
            ok(content='{"name": "Ada", "age": 30}'),
        ]
    )
    client = make_client(pool, transport, max_rotations=1)

    result = await client.complete_json(MESSAGES, Person)

    assert result.data == Person(name="Ada", age=30)
    assert result.repairs == 1


# --- misc -----------------------------------------------------------------


def test_extract_json_handles_bare_and_fenced():
    assert extract_json('{"a": 1}') == '{"a": 1}'
    assert extract_json('```json\n{"a": 1}\n```') == '{"a": 1}'
    assert extract_json('```\n{"a": 1}\n```') == '{"a": 1}'


def test_extract_json_handles_prose_and_nested_braces():
    assert extract_json('here you go: {"a": 1} thanks') == '{"a": 1}'
    assert extract_json('{"a": {"b": 1}}') == '{"a": {"b": 1}}'


def test_extract_json_returns_input_unchanged_when_no_json_found():
    assert extract_json("no json here at all") == "no json here at all"


async def test_missing_choices_is_treated_as_transient_and_rotates():
    """A malformed 200 must not blow up the caller with a raw KeyError -- it's
    treated like any other server-side blip and rotated past."""
    cfg1, cfg2 = two_entries()
    pool = make_pool([cfg1, cfg2])
    transport = ScriptedTransport([httpx.Response(200, json={"id": "no-choices-here"}), ok()])
    client = make_client(pool, transport, max_rotations=2)

    response = await client.complete(MESSAGES)

    assert response.rotations == 1
    entry1 = pool.get(cfg1.entry_id)
    assert entry1.status is EntryStatus.HEALTHY
    assert entry1.error_count == 1


async def test_aclose_is_idempotent_and_safe():
    cfg = make_config()
    pool = make_pool([cfg])
    client = LLMClient(pool, max_rotations=1, sleep=make_sleep())

    await client._http()  # forces creation of the owned httpx.AsyncClient
    await client.aclose()
    assert client._client is None
    await client.aclose()  # must not raise on a second close
    assert client._client is None


async def test_api_key_never_leaks_into_exception_text():
    secret = "sk-SUPER-SECRET-DO-NOT-LEAK"
    cfg = make_config(key=secret)
    pool = make_pool([cfg])

    transport = ScriptedTransport([error_response(400, message="malformed request")])
    client = make_client(pool, transport, max_rotations=1)
    with pytest.raises(LLMError) as excinfo:
        await client.complete(MESSAGES)
    assert secret not in str(excinfo.value)

    transport2 = ScriptedTransport([error_response(429), error_response(429)])
    client2 = make_client(pool, transport2, max_rotations=2)
    with pytest.raises(AllProvidersExhausted) as excinfo2:
        await client2.complete(MESSAGES)
    assert secret not in str(excinfo2.value)
    assert secret not in " ".join(excinfo2.value.attempts)
