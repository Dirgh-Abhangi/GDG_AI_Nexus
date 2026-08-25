"""Application settings.

The one non-obvious piece here is ``LLM_POOL``. Groq applies rate limits at the
organization level rather than per key, so rotating many keys from a single Groq
account buys no extra throughput at all. The pool therefore stores full provider
descriptors -- provider, base URL, key, model -- so it can rotate across
*accounts and providers*, which does raise the ceiling and also survives one
provider failing mid-demo.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parent.parent

Provider = Literal["groq", "deepseek", "cerebras", "openrouter", "openai", "custom"]

#: Default OpenAI-compatible chat-completions base URLs, so pool entries only
#: need an explicit ``base_url`` when using an unlisted provider.
PROVIDER_BASE_URLS: dict[str, str] = {
    "groq": "https://api.groq.com/openai/v1",
    "deepseek": "https://api.deepseek.com/v1",
    "cerebras": "https://api.cerebras.ai/v1",
    "openrouter": "https://openrouter.ai/api/v1",
    "openai": "https://api.openai.com/v1",
}

#: Sensible per-provider defaults for the two model roles the pipeline uses:
#: a large model for grounded answers, a fast cheap one for intent + query rewrite.
#:
#: Providers retire models without warning: Groq's llama-3.3-70b-versatile and
#: llama-3.1-8b-instant were the documented defaults and have since been removed,
#: which surfaces as a 404 on the first call. If that happens, list what the
#: account can actually reach and update this map:
#:     GET https://api.groq.com/openai/v1/models
PROVIDER_DEFAULT_MODELS: dict[str, tuple[str, str]] = {
    # Qwen 3.6 for both roles. Groq lists no smaller Qwen, so the fast pass runs
    # on the same model; it also means both passes draw on Qwen's daily budget
    # rather than splitting across two, which is worth watching under load.
    "groq": ("qwen/qwen3.6-27b", "qwen/qwen3.6-27b"),
    "deepseek": ("deepseek-chat", "deepseek-chat"),
    "cerebras": ("llama-3.3-70b", "llama3.1-8b"),
    "openrouter": ("meta-llama/llama-3.3-70b-instruct", "meta-llama/llama-3.1-8b-instruct"),
    "openai": ("gpt-4o-mini", "gpt-4o-mini"),
}


class PoolEntryConfig(BaseModel):
    """One credential in the rotation.

    ``account_label`` exists purely so the dashboard can show that two entries
    share a billing account and therefore share a rate-limit bucket.
    """

    provider: Provider = "groq"
    api_key: str
    base_url: str | None = None
    model: str | None = None
    fast_model: str | None = None
    account_label: str = "default"
    enabled: bool = True
    #: "low" | "medium" | "high", or None to omit the parameter entirely.
    #: Only sent when set, because providers without reasoning models reject it.
    reasoning_effort: str | None = None

    def resolved_base_url(self) -> str:
        if self.base_url:
            return self.base_url.rstrip("/")
        try:
            return PROVIDER_BASE_URLS[self.provider]
        except KeyError as exc:  # pragma: no cover - guarded by validation below
            raise ValueError(
                f"provider {self.provider!r} has no default base_url; set base_url explicitly"
            ) from exc

    def resolved_model(self) -> str:
        if self.model:
            return self.model
        return PROVIDER_DEFAULT_MODELS.get(self.provider, ("", ""))[0]

    def resolved_fast_model(self) -> str:
        if self.fast_model:
            return self.fast_model
        default = PROVIDER_DEFAULT_MODELS.get(self.provider, ("", ""))[1]
        # Fall back to the answer model rather than to an empty string, so a
        # custom provider with a single model still works without extra config.
        return default or self.resolved_model()

    def resolved_reasoning_effort(self, model: str) -> str | None:
        """Reasoning models spend part of ``max_tokens`` thinking before they
        write anything, and an exhausted budget returns empty content with
        ``finish_reason="length"`` rather than an error.

        Defaulting these to "low" cuts that overhead roughly fourfold on Groq's
        gpt-oss models. This pipeline extracts fields and answers from supplied
        context; it does not need long deliberation, and the grounding gate is
        what guards correctness anyway.
        """
        if self.reasoning_effort:
            return self.reasoning_effort
        lowered = model.lower()
        # The accepted vocabulary differs by model family, and sending the wrong
        # word is a 400 the client refuses to rotate past, so every call fails.
        # Qwen on Groq takes only none/default; gpt-oss takes low/medium/high.
        if "qwen" in lowered:
            return "none"
        if any(marker in lowered for marker in ("gpt-oss", "o1-", "o3-")):
            return "low"
        return None

    @property
    def entry_id(self) -> str:
        """Stable identity for health tracking. Never contains the secret itself."""
        tail = self.api_key[-4:] if len(self.api_key) >= 4 else "????"
        return f"{self.provider}:{self.account_label}:{tail}"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "GDG Club FAQ Assistant"
    debug: bool = False

    # Local development runs the pgvector container from docker-compose.yml.
    # Host port 15432 sits clear of the 5432-5436 range used by other local
    # Postgres containers. Production overrides this with the Neon URL.
    database_url: str = "postgresql+psycopg://gdg:gdg_local_dev@localhost:15432/gdg_faq"

    # --- LLM pool -------------------------------------------------------
    # JSON list, e.g.
    #   LLM_POOL='[{"provider":"groq","api_key":"gsk_...","account_label":"main"}]'
    llm_pool: list[PoolEntryConfig] = Field(default_factory=list)
    max_pool_rotations: int = 4
    request_timeout_seconds: float = 45.0
    cooldown_default_seconds: float = 60.0
    #: Upper bound on a cooldown, however long the provider asks for.
    #: Groq answers a 429 with retry-after values in the hundreds of seconds even
    #: when the limit that tripped resets in under a minute, which takes the whole
    #: pool out of service for far longer than necessary. Re-probing early costs
    #: one request out of a daily allowance; over-cooling costs a dead assistant.
    max_cooldown_seconds: float = 90.0

    # --- Embeddings -----------------------------------------------------
    gemini_api_key: str | None = None
    jina_api_key: str | None = None
    embedding_model: str = "gemini-embedding-001"
    embedding_dimensions: int = 768

    # --- Retrieval ------------------------------------------------------
    retrieval_top_k: int = 6
    history_turns: int = 6

    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])

    @field_validator("llm_pool", mode="before")
    @classmethod
    def _parse_pool(cls, value: Any) -> Any:
        """Accept a JSON string from the environment, or a real list in tests."""
        if value is None or value == "":
            return []
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    "LLM_POOL must be a JSON list of pool entries, e.g. "
                    '[{"provider":"groq","api_key":"gsk_..."}]'
                ) from exc
            if not isinstance(parsed, list):
                raise ValueError("LLM_POOL must be a JSON *list* of pool entries")
            return parsed
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_origins(cls, value: Any) -> Any:
        if isinstance(value, str):
            if value.startswith("["):
                return json.loads(value)
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    def enabled_pool_entries(self) -> list[PoolEntryConfig]:
        return [entry for entry in self.llm_pool if entry.enabled and entry.api_key]


@lru_cache
def get_settings() -> Settings:
    return Settings()
