"""The credential pool.

Rotation exists because Groq applies rate limits at the **organization** level,
not per key: several keys minted from one Groq account share a single bucket and
deliver no extra throughput. Real headroom comes from rotating across separate
accounts and across providers, which is why an entry is a full provider
descriptor rather than a bare key string.

Health is held in memory so ``acquire`` costs no database round trip, and
mirrored through a :class:`HealthStore` so it survives a serverless cold start.
The store is pluggable mainly so the test suite can run the whole state machine
with no database at all.
"""

from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Callable, Iterable, Sequence
from typing import Protocol

from app.config import PoolEntryConfig, get_settings
from app.llm.types import (
    AllProvidersExhausted,
    EmptyPoolError,
    EntryHealth,
    EntryStatus,
    PoolEntry,
    Usage,
)

logger = logging.getLogger(__name__)

EPOCH = dt.datetime.min.replace(tzinfo=dt.UTC)


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


class HealthStore(Protocol):
    """Persistence for pool health across process restarts."""

    def load(self) -> dict[str, dict]: ...

    def save(self, entry: PoolEntry) -> None: ...


class NullHealthStore:
    """No-op store. Health lives only for the life of the process."""

    def load(self) -> dict[str, dict]:
        return {}

    def save(self, entry: PoolEntry) -> None:
        return None


class KeyPool:
    def __init__(
        self,
        entries: Sequence[PoolEntryConfig],
        *,
        store: HealthStore | None = None,
        default_cooldown: float | None = None,
        clock: Callable[[], dt.datetime] = utcnow,
    ) -> None:
        settings = get_settings()
        self._clock = clock
        self._store: HealthStore = store or NullHealthStore()
        self._default_cooldown = (
            default_cooldown if default_cooldown is not None else settings.cooldown_default_seconds
        )
        self._max_cooldown = settings.max_cooldown_seconds
        self._entries: list[PoolEntry] = [PoolEntry(config=config) for config in entries]
        self._by_id: dict[str, PoolEntry] = {e.entry_id: e for e in self._entries}

        if len(self._by_id) != len(self._entries):
            # Two identical credentials would double-count health and waste a
            # rotation slot on a key that is already cooling.
            logger.warning("duplicate pool entries detected; later duplicates are ignored")
            self._entries = list(self._by_id.values())

        self._restore()

    # --- construction ----------------------------------------------------

    @classmethod
    def from_settings(cls, *, store: HealthStore | None = None, **kwargs) -> KeyPool:
        return cls(get_settings().enabled_pool_entries(), store=store, **kwargs)

    def _restore(self) -> None:
        try:
            persisted = self._store.load()
        except Exception:  # pragma: no cover - persistence must never break startup
            logger.exception("could not load pool health; starting from a clean slate")
            return

        now = self._clock()
        for entry in self._entries:
            state = persisted.get(entry.entry_id)
            if not state:
                continue
            entry.success_count = state.get("success_count", 0)
            entry.error_count = state.get("error_count", 0)
            entry.rate_limit_count = state.get("rate_limit_count", 0)
            entry.prompt_tokens = state.get("prompt_tokens", 0)
            entry.completion_tokens = state.get("completion_tokens", 0)
            entry.last_error = state.get("last_error")
            entry.last_used_at = state.get("last_used_at")
            entry.cooldown_until = state.get("cooldown_until")

            status = state.get("status")
            # A key that was dead in a previous process is given another chance
            # here: credentials get rotated and fixed between deploys, and a
            # permanently dead entry would otherwise never recover without a
            # manual reset.
            if status == EntryStatus.COOLING and entry.cooldown_until:
                # Cap on the way in as well as on the way out. A cooldown written
                # by an older process, or under an older cap, would otherwise
                # outlive its usefulness and keep a working key benched.
                ceiling = now + dt.timedelta(seconds=self._max_cooldown)
                entry.cooldown_until = min(entry.cooldown_until, ceiling)
                entry.status = EntryStatus.COOLING
                entry.refresh_status(now)

    # --- selection -------------------------------------------------------

    @property
    def size(self) -> int:
        return len(self._entries)

    def available_count(self) -> int:
        now = self._clock()
        return sum(1 for entry in self._entries if entry.is_available(now))

    def acquire(self, exclude: Iterable[str] = ()) -> PoolEntry:
        """Return the least recently used available entry.

        ``exclude`` holds entries already tried for the current request, so one
        request never burns two of its rotations on the same credential.
        """
        if not self._entries:
            raise EmptyPoolError(
                "No LLM credentials configured. Set LLM_POOL in backend/.env -- see "
                ".env.example for the JSON format."
            )

        now = self._clock()
        excluded = set(exclude)
        for entry in self._entries:
            entry.refresh_status(now)

        candidates = [
            entry
            for entry in self._entries
            if entry.is_available(now) and entry.entry_id not in excluded
        ]
        if not candidates:
            raise AllProvidersExhausted(
                self._exhaustion_message(now, excluded),
                attempts=sorted(excluded),
            )

        # Least recently used, with list order as a deterministic tie-break so a
        # cold pool is exercised in configuration order rather than arbitrarily.
        entry = min(
            candidates,
            key=lambda e: (e.last_used_at or EPOCH, self._entries.index(e)),
        )
        entry.last_used_at = now
        return entry

    def _exhaustion_message(self, now: dt.datetime, excluded: set[str]) -> str:
        cooling = [e for e in self._entries if e.status is EntryStatus.COOLING]
        dead = [e for e in self._entries if e.status is EntryStatus.DEAD]
        if cooling and not dead:
            wait = min(
                (e.cooldown_until - now).total_seconds()
                for e in cooling
                if e.cooldown_until is not None
            )
            return (
                f"All {len(self._entries)} pool entries are rate-limited. "
                f"The first frees up in about {max(0, int(wait))}s."
            )
        if dead and len(dead) == len(self._entries):
            return (
                f"All {len(dead)} pool entries were rejected by their providers. "
                "Check the API keys in LLM_POOL."
            )
        return (
            f"No pool entry available: {len(cooling)} cooling, {len(dead)} rejected, "
            f"{len(excluded)} already tried for this request."
        )

    # --- reporting -------------------------------------------------------

    def report_success(self, entry: PoolEntry, usage: Usage | None = None) -> None:
        entry.status = EntryStatus.HEALTHY
        entry.cooldown_until = None
        entry.success_count += 1
        entry.last_error = None
        if usage is not None:
            entry.prompt_tokens += usage.prompt_tokens
            entry.completion_tokens += usage.completion_tokens
        self._persist(entry)

    def report_rate_limited(self, entry: PoolEntry, retry_after: float | None = None) -> None:
        cooldown = retry_after if retry_after and retry_after > 0 else self._default_cooldown
        # Honour the provider's hint, but not without limit. Groq answers with
        # retry-after values in the hundreds of seconds even when the limit that
        # tripped resets in under a minute; obeying that literally leaves the
        # assistant dead for ten minutes after one burst.
        cooldown = min(cooldown, self._max_cooldown)
        entry.status = EntryStatus.COOLING
        entry.cooldown_until = self._clock() + dt.timedelta(seconds=cooldown)
        entry.rate_limit_count += 1
        entry.last_error = f"rate limited; cooling for {cooldown:.0f}s"
        logger.warning("pool entry %s rate limited, cooling %.0fs", entry.entry_id, cooldown)
        self._persist(entry)

    def report_auth_error(self, entry: PoolEntry, message: str = "") -> None:
        entry.status = EntryStatus.DEAD
        entry.cooldown_until = None
        entry.error_count += 1
        entry.last_error = message or "credentials rejected"
        logger.error("pool entry %s rejected: %s", entry.entry_id, entry.last_error)
        self._persist(entry)

    def report_error(self, entry: PoolEntry, message: str) -> None:
        """A transient failure. The entry stays healthy -- a provider blip is not
        evidence that this credential is bad."""
        entry.error_count += 1
        entry.last_error = message
        self._persist(entry)

    def _persist(self, entry: PoolEntry) -> None:
        try:
            self._store.save(entry)
        except Exception:  # pragma: no cover - telemetry must not break a request
            logger.exception("could not persist health for %s", entry.entry_id)

    # --- introspection ---------------------------------------------------

    def get(self, entry_id: str) -> PoolEntry | None:
        return self._by_id.get(entry_id)

    def health(self) -> list[EntryHealth]:
        now = self._clock()
        snapshots: list[EntryHealth] = []
        for entry in self._entries:
            entry.refresh_status(now)
            remaining = 0.0
            if entry.status is EntryStatus.COOLING and entry.cooldown_until:
                remaining = max(0.0, (entry.cooldown_until - now).total_seconds())
            snapshots.append(
                EntryHealth(
                    entry_id=entry.entry_id,
                    provider=entry.provider,
                    account_label=entry.account_label,
                    status=str(entry.status),
                    model=entry.config.resolved_model(),
                    cooldown_until=entry.cooldown_until,
                    last_used_at=entry.last_used_at,
                    success_count=entry.success_count,
                    error_count=entry.error_count,
                    rate_limit_count=entry.rate_limit_count,
                    prompt_tokens=entry.prompt_tokens,
                    completion_tokens=entry.completion_tokens,
                    last_error=entry.last_error,
                    seconds_until_available=remaining,
                )
            )
        return snapshots
