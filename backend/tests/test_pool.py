"""Tests for the LLM credential pool (`app.llm.pool.KeyPool`).

These exercise the pool's whole state machine -- selection, cooldown, death,
exhaustion, and persistence -- entirely in memory. A fake clock replaces
``datetime.now`` so cooldown expiry is deterministic and instant, and a small
fake ``HealthStore`` (or ``NullHealthStore``) replaces the database so nothing
here touches the network or a real database.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.config import PoolEntryConfig
from app.llm.pool import KeyPool, NullHealthStore
from app.llm.types import (
    AllProvidersExhausted,
    EmptyPoolError,
    EntryStatus,
    Usage,
)


class FakeClock:
    """A controllable clock so cooldown expiry never needs a real sleep."""

    def __init__(self, start: datetime | None = None) -> None:
        self.now = start or datetime(2026, 1, 1, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


class RecordingHealthStore:
    """A fake HealthStore that records ``save()`` calls and can be pre-seeded
    or made to fail, so persistence behaviour is testable with no database."""

    def __init__(
        self,
        initial: dict[str, dict] | None = None,
        *,
        raise_on_load: bool = False,
        raise_on_save: bool = False,
    ) -> None:
        self._initial = initial or {}
        self.raise_on_load = raise_on_load
        self.raise_on_save = raise_on_save
        self.saved: list[str] = []

    def load(self) -> dict[str, dict]:
        if self.raise_on_load:
            raise RuntimeError("boom: load failed")
        return self._initial

    def save(self, entry) -> None:
        if self.raise_on_save:
            raise RuntimeError("boom: save failed")
        self.saved.append(entry.entry_id)


def make_config(
    provider: str = "groq",
    api_key: str = "sk-test0000",
    account_label: str = "default",
    **kwargs,
) -> PoolEntryConfig:
    return PoolEntryConfig(
        provider=provider, api_key=api_key, account_label=account_label, **kwargs
    )


ENTRY_A = make_config(provider="groq", api_key="sk-aaaaaaaaaaaa1111", account_label="acct-a")
ENTRY_B = make_config(provider="groq", api_key="sk-bbbbbbbbbbbb2222", account_label="acct-b")
ENTRY_C = make_config(provider="deepseek", api_key="sk-cccccccccccc3333", account_label="acct-c")


def build_pool(configs, *, store=None, clock=None, default_cooldown: float = 60.0) -> KeyPool:
    return KeyPool(
        configs,
        store=store or NullHealthStore(),
        clock=clock or FakeClock(),
        default_cooldown=default_cooldown,
    )


# --- selection ---------------------------------------------------------


def test_acquire_returns_entries_in_configuration_order_when_fresh():
    pool = build_pool([ENTRY_A, ENTRY_B, ENTRY_C])
    assert pool.acquire().entry_id == ENTRY_A.entry_id


def test_acquire_round_robins_across_entries():
    """The whole point of the pool is that one request doesn't keep hammering
    the same credential; each acquire() must pick the least-recently-used
    entry rather than the same one every time."""
    clock = FakeClock()
    pool = build_pool([ENTRY_A, ENTRY_B, ENTRY_C], clock=clock)

    seen = []
    for _ in range(3):
        entry = pool.acquire()
        seen.append(entry.entry_id)
        clock.advance(1)

    assert seen == [ENTRY_A.entry_id, ENTRY_B.entry_id, ENTRY_C.entry_id]
    # A fourth call wraps back around to the now-least-recently-used entry.
    assert pool.acquire().entry_id == ENTRY_A.entry_id


def test_acquire_exclude_skips_named_entries():
    pool = build_pool([ENTRY_A, ENTRY_B, ENTRY_C])
    entry = pool.acquire(exclude={ENTRY_A.entry_id, ENTRY_B.entry_id})
    assert entry.entry_id == ENTRY_C.entry_id


def test_single_entry_pool_returns_same_entry_repeatedly():
    pool = build_pool([ENTRY_A])
    first = pool.acquire()
    second = pool.acquire()
    assert first.entry_id == second.entry_id == ENTRY_A.entry_id


def test_empty_pool_raises_with_setup_guidance():
    pool = build_pool([])
    with pytest.raises(EmptyPoolError, match="LLM_POOL"):
        pool.acquire()


# --- rate limiting -------------------------------------------------------


def test_report_rate_limited_sets_cooling_and_counts():
    clock = FakeClock()
    pool = build_pool([ENTRY_A], clock=clock)
    entry = pool.acquire()

    pool.report_rate_limited(entry, retry_after=30)

    assert entry.status is EntryStatus.COOLING
    assert entry.rate_limit_count == 1
    assert not entry.is_available(clock.now)


def test_cooling_entry_is_skipped_in_favor_of_a_healthy_sibling():
    pool = build_pool([ENTRY_A, ENTRY_B])
    pool.report_rate_limited(pool.get(ENTRY_A.entry_id), retry_after=30)

    assert pool.acquire().entry_id == ENTRY_B.entry_id


def test_cooldown_expires_after_the_clock_advances():
    """One 429 must not permanently shrink the pool -- recovery is automatic
    once the cooldown window passes, with no extra call needed."""
    clock = FakeClock()
    pool = build_pool([ENTRY_A], clock=clock)
    entry = pool.acquire()
    pool.report_rate_limited(entry, retry_after=30)

    clock.advance(31)

    recovered = pool.acquire()
    assert recovered.entry_id == ENTRY_A.entry_id
    assert recovered.status is EntryStatus.HEALTHY


@pytest.mark.parametrize("retry_after", [None, 0, -5])
def test_report_rate_limited_falls_back_to_default_cooldown(retry_after):
    """A missing or nonsensical retry-after must not cool an entry for zero
    seconds -- that would defeat the whole point of cooling it."""
    clock = FakeClock()
    pool = build_pool([ENTRY_A], clock=clock, default_cooldown=45.0)
    entry = pool.acquire()

    pool.report_rate_limited(entry, retry_after=retry_after)

    assert entry.cooldown_until == clock.now + timedelta(seconds=45.0)


# --- auth failure ----------------------------------------------------------


def test_report_auth_error_sets_dead_and_counts():
    pool = build_pool([ENTRY_A])
    entry = pool.acquire()

    pool.report_auth_error(entry, message="invalid api key")

    assert entry.status is EntryStatus.DEAD
    assert entry.error_count == 1
    assert entry.last_error == "invalid api key"


def test_dead_entry_never_recovers_on_its_own():
    """Unlike cooling, death does not heal with time -- an expired cooldown
    means nothing for a credential the provider outright rejected."""
    clock = FakeClock()
    pool = build_pool([ENTRY_A, ENTRY_B], clock=clock)
    pool.report_auth_error(pool.get(ENTRY_A.entry_id))

    clock.advance(10_000_000)

    for _ in range(5):
        assert pool.acquire().entry_id == ENTRY_B.entry_id


# --- exhaustion --------------------------------------------------------


def test_all_entries_cooling_raises_with_wait_estimate():
    clock = FakeClock()
    pool = build_pool([ENTRY_A, ENTRY_B], clock=clock, default_cooldown=20.0)
    for config in (ENTRY_A, ENTRY_B):
        pool.report_rate_limited(pool.get(config.entry_id), retry_after=20)

    with pytest.raises(AllProvidersExhausted) as exc_info:
        pool.acquire()

    assert "20" in str(exc_info.value)


def test_all_entries_dead_raises_pointing_at_api_keys():
    pool = build_pool([ENTRY_A, ENTRY_B])
    for config in (ENTRY_A, ENTRY_B):
        pool.report_auth_error(pool.get(config.entry_id))

    with pytest.raises(AllProvidersExhausted, match="API keys"):
        pool.acquire()


def test_available_count_reflects_cooling_and_dead_transitions():
    clock = FakeClock()
    pool = build_pool([ENTRY_A, ENTRY_B, ENTRY_C], clock=clock)
    assert pool.available_count() == 3

    pool.report_rate_limited(pool.get(ENTRY_A.entry_id), retry_after=30)
    assert pool.available_count() == 2

    pool.report_auth_error(pool.get(ENTRY_B.entry_id))
    assert pool.available_count() == 1

    clock.advance(31)
    assert pool.available_count() == 2  # A recovers; B stays dead permanently


# --- success reporting -----------------------------------------------------


def test_report_success_counts_and_clears_last_error():
    pool = build_pool([ENTRY_A])
    entry = pool.acquire()
    entry.last_error = "previous blip"

    pool.report_success(entry, Usage(prompt_tokens=10, completion_tokens=5))
    pool.report_success(entry, Usage(prompt_tokens=7, completion_tokens=3))

    assert entry.success_count == 2
    assert entry.prompt_tokens == 17
    assert entry.completion_tokens == 8
    assert entry.last_error is None


def test_report_success_heals_a_cooling_entry():
    pool = build_pool([ENTRY_A])
    entry = pool.acquire()
    pool.report_rate_limited(entry, retry_after=30)
    assert entry.status is EntryStatus.COOLING

    pool.report_success(entry)

    assert entry.status is EntryStatus.HEALTHY
    assert entry.cooldown_until is None


def test_report_error_is_transient_and_stays_healthy():
    """A single provider hiccup shouldn't cost the credential its spot in
    rotation -- only rate limits and auth failures do that."""
    pool = build_pool([ENTRY_A, ENTRY_B])
    entry = pool.get(ENTRY_A.entry_id)

    pool.report_error(entry, "connection reset")

    assert entry.status is EntryStatus.HEALTHY
    assert entry.error_count == 1
    assert entry.last_error == "connection reset"
    assert pool.acquire().entry_id == ENTRY_A.entry_id


# --- health snapshots --------------------------------------------------


def test_health_returns_one_snapshot_per_entry_with_matching_counters():
    pool = build_pool([ENTRY_A, ENTRY_B])
    pool.report_success(pool.get(ENTRY_A.entry_id), Usage(prompt_tokens=1, completion_tokens=2))
    pool.report_rate_limited(pool.get(ENTRY_B.entry_id), retry_after=30)

    snapshots = {h.entry_id: h for h in pool.health()}
    assert len(snapshots) == 2
    assert snapshots[ENTRY_A.entry_id].success_count == 1
    assert snapshots[ENTRY_A.entry_id].prompt_tokens == 1
    assert snapshots[ENTRY_B.entry_id].status == "cooling"
    assert snapshots[ENTRY_B.entry_id].rate_limit_count == 1


def test_health_snapshots_never_expose_the_raw_api_key():
    """Health snapshots are rendered on a dashboard -- leaking the secret
    there would be a credential disclosure, not just a cosmetic bug."""
    secret = "sk-super-secret-1234567890"
    config = make_config(api_key=secret, account_label="dash-check")
    pool = build_pool([config])
    pool.report_rate_limited(pool.get(config.entry_id), retry_after=30)

    for snapshot in pool.health():
        for field_name in snapshot.__dataclass_fields__:
            value = getattr(snapshot, field_name)
            assert secret not in str(value)


def test_seconds_until_available_zero_when_healthy_positive_when_cooling():
    pool = build_pool([ENTRY_A, ENTRY_B])
    pool.report_rate_limited(pool.get(ENTRY_A.entry_id), retry_after=30)

    snapshots = {h.entry_id: h for h in pool.health()}
    assert snapshots[ENTRY_A.entry_id].seconds_until_available > 0
    assert snapshots[ENTRY_B.entry_id].seconds_until_available == 0


# --- persistence -------------------------------------------------------


def test_save_is_called_on_success_rate_limit_and_auth_error():
    store = RecordingHealthStore()
    pool = build_pool([ENTRY_A], store=store)
    entry = pool.acquire()

    pool.report_success(entry)
    pool.report_rate_limited(entry, retry_after=30)
    pool.report_auth_error(entry)

    assert store.saved == [ENTRY_A.entry_id, ENTRY_A.entry_id, ENTRY_A.entry_id]


def test_store_restores_a_still_cooling_entry_as_unavailable():
    """Stops a serverless cold start from immediately burning a rotation slot
    on a key that a previous process already learned is rate-limited."""
    clock = FakeClock()
    future = clock.now + timedelta(seconds=100)
    store = RecordingHealthStore(
        initial={
            ENTRY_A.entry_id: {
                "status": "cooling",
                "cooldown_until": future,
                "rate_limit_count": 1,
            },
        }
    )
    pool = build_pool([ENTRY_A, ENTRY_B], store=store, clock=clock)

    assert pool.get(ENTRY_A.entry_id).status is EntryStatus.COOLING
    assert pool.acquire().entry_id == ENTRY_B.entry_id


def test_store_restores_an_expired_cooldown_as_available():
    clock = FakeClock()
    past = clock.now - timedelta(seconds=5)
    store = RecordingHealthStore(
        initial={
            ENTRY_A.entry_id: {
                "status": "cooling",
                "cooldown_until": past,
                "rate_limit_count": 1,
            },
        }
    )
    pool = build_pool([ENTRY_A], store=store, clock=clock)

    entry = pool.get(ENTRY_A.entry_id)
    assert entry.status is EntryStatus.HEALTHY
    assert entry.cooldown_until is None


def test_pool_construction_survives_a_load_failure():
    """Telemetry failing at startup is not a reason to take the assistant
    down."""
    store = RecordingHealthStore(raise_on_load=True)
    pool = build_pool([ENTRY_A, ENTRY_B], store=store)

    assert pool.size == 2
    assert pool.acquire().entry_id == ENTRY_A.entry_id


def test_report_success_survives_a_save_failure():
    store = RecordingHealthStore(raise_on_save=True)
    pool = build_pool([ENTRY_A], store=store)
    entry = pool.acquire()

    pool.report_success(entry)  # must not raise

    assert entry.success_count == 1


# --- config edge cases -------------------------------------------------


def test_duplicate_entry_ids_are_deduplicated():
    dup = make_config(provider="groq", api_key="sk-aaaaaaaaaaaa1111", account_label="acct-a")
    pool = build_pool([ENTRY_A, dup, ENTRY_B])
    assert pool.size == 2


def test_entry_id_contains_provider_label_and_only_the_key_tail():
    config = make_config(
        provider="cerebras", api_key="sk-verysecretlongkey9999", account_label="lab1"
    )
    assert config.entry_id == "cerebras:lab1:9999"
    assert "verysecretlongkey" not in config.entry_id
