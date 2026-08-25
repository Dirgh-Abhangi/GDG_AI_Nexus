"""Shared types for the LLM layer.

Kept separate from ``pool`` and ``client`` so both can depend on these without
importing each other.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from app.config import PoolEntryConfig


class EntryStatus(StrEnum):
    HEALTHY = "healthy"
    #: Rate-limited. Temporary -- returns to healthy once ``cooldown_until`` passes.
    COOLING = "cooling"
    #: Rejected our credentials. Permanent for this process; retrying only wastes
    #: a rotation slot on every subsequent request.
    DEAD = "dead"


@dataclass(slots=True)
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    @classmethod
    def from_payload(cls, payload: dict[str, Any] | None) -> Usage:
        payload = payload or {}
        return cls(
            prompt_tokens=int(payload.get("prompt_tokens") or 0),
            completion_tokens=int(payload.get("completion_tokens") or 0),
        )


@dataclass(slots=True)
class ChatResponse:
    content: str
    usage: Usage
    model: str
    provider: str
    #: Which pool entry served this. Recorded on every message row so the
    #: dashboard can attribute load and failures back to a specific credential.
    entry_id: str
    latency_ms: int
    finish_reason: str | None = None
    #: How many pool entries were tried before this one succeeded. Zero means
    #: first pick; anything higher means the pool absorbed a failure.
    rotations: int = 0


@dataclass(slots=True)
class PoolEntry:
    """One credential plus its live health.

    Health lives on the entry rather than in a side table so ``acquire`` can make
    its decision without a database round trip on the hot path.
    """

    config: PoolEntryConfig
    status: EntryStatus = EntryStatus.HEALTHY
    cooldown_until: dt.datetime | None = None
    last_used_at: dt.datetime | None = None
    success_count: int = 0
    error_count: int = 0
    rate_limit_count: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    last_error: str | None = None

    @property
    def entry_id(self) -> str:
        return self.config.entry_id

    @property
    def provider(self) -> str:
        return self.config.provider

    @property
    def account_label(self) -> str:
        return self.config.account_label

    def is_available(self, now: dt.datetime) -> bool:
        if self.status is EntryStatus.DEAD:
            return False
        if self.status is EntryStatus.COOLING:
            return self.cooldown_until is None or self.cooldown_until <= now
        return True

    def refresh_status(self, now: dt.datetime) -> None:
        """Promote an expired cooldown back to healthy."""
        if (
            self.status is EntryStatus.COOLING
            and self.cooldown_until is not None
            and self.cooldown_until <= now
        ):
            self.status = EntryStatus.HEALTHY
            self.cooldown_until = None


@dataclass(slots=True)
class EntryHealth:
    """A read-only snapshot for the dashboard. Never carries the API key."""

    entry_id: str
    provider: str
    account_label: str
    status: str
    model: str
    cooldown_until: dt.datetime | None
    last_used_at: dt.datetime | None
    success_count: int
    error_count: int
    rate_limit_count: int
    prompt_tokens: int
    completion_tokens: int
    last_error: str | None
    seconds_until_available: float = 0.0


# --- errors ---------------------------------------------------------------


class LLMError(RuntimeError):
    """Base class for every failure this layer raises."""


class EmptyPoolError(LLMError):
    """No credentials configured at all -- a setup problem, not a runtime one."""


class AllProvidersExhausted(LLMError):
    """Every entry was tried, or every entry is cooling or dead.

    Callers turn this into a graceful "the assistant is busy" reply rather than
    letting a stack trace reach the user.
    """

    def __init__(self, message: str, attempts: list[str] | None = None) -> None:
        super().__init__(message)
        self.attempts: list[str] = attempts or []


class StructuredOutputError(LLMError):
    """The model would not produce output matching the requested schema."""

    def __init__(self, message: str, raw: str = "") -> None:
        super().__init__(message)
        self.raw = raw


@dataclass(slots=True)
class ProviderCallError(Exception):
    """Internal: one HTTP attempt failed. Classified so the client can decide
    whether to cool the entry, kill it, or simply retry."""

    kind: str  # "rate_limit" | "auth" | "server" | "network" | "bad_request"
    message: str
    retry_after: float | None = None
    status_code: int | None = None
    headers: dict[str, str] = field(default_factory=dict)

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"{self.kind}: {self.message}"
