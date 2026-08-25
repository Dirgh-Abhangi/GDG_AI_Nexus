"""Tests for database-backed pool health.

Marked ``pg`` because this is the one part of the LLM layer whose behaviour is
only real against Postgres -- it exists specifically to survive a process
restart, which an in-memory fake cannot demonstrate.

Run with:  pytest -m pg
"""

from __future__ import annotations

import datetime as dt

import pytest

from app.config import PoolEntryConfig
from app.db.models import LLMKeyHealth
from app.db.session import session_scope
from app.llm.health_store import DbHealthStore
from app.llm.pool import KeyPool
from app.llm.types import EntryStatus, Usage

pytestmark = pytest.mark.pg

#: Test rows are namespaced so a failed run can never be mistaken for real
#: credential health on the dashboard.
TEST_ACCOUNT = "pytest-health-store"


def _config(key: str = "gsk_testkey_abcd") -> PoolEntryConfig:
    return PoolEntryConfig(provider="groq", api_key=key, account_label=TEST_ACCOUNT)


@pytest.fixture(autouse=True)
def clean_rows():
    def purge():
        with session_scope() as session:
            session.query(LLMKeyHealth).filter(LLMKeyHealth.account_label == TEST_ACCOUNT).delete()

    purge()
    yield
    purge()


class FrozenClock:
    def __init__(self) -> None:
        self.now = dt.datetime(2026, 6, 1, 12, 0, tzinfo=dt.UTC)

    def __call__(self) -> dt.datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += dt.timedelta(seconds=seconds)


def test_success_is_written_to_the_database():
    pool = KeyPool([_config()], store=DbHealthStore())
    entry = pool.acquire()
    pool.report_success(entry, Usage(prompt_tokens=100, completion_tokens=40))

    with session_scope() as session:
        row = session.get(LLMKeyHealth, entry.entry_id)
        assert row is not None
        assert row.status == "healthy"
        assert row.success_count == 1
        assert row.prompt_tokens == 100
        assert row.completion_tokens == 40
        assert row.provider == "groq"


def test_cooldown_survives_a_process_restart():
    """The whole point of persisting health: a fresh process must not spend a
    rotation rediscovering a key that is still rate-limited."""
    clock = FrozenClock()
    first = KeyPool([_config()], store=DbHealthStore(), clock=clock)
    pool_entry = first.acquire()
    first.report_rate_limited(pool_entry, retry_after=300)

    # A brand-new pool, as a cold serverless invocation would build.
    revived = KeyPool([_config()], store=DbHealthStore(), clock=clock)
    assert revived.available_count() == 0
    assert revived.get(pool_entry.entry_id).status is EntryStatus.COOLING


def test_expired_cooldown_is_available_after_restart():
    clock = FrozenClock()
    first = KeyPool([_config()], store=DbHealthStore(), clock=clock)
    first.report_rate_limited(first.acquire(), retry_after=60)

    clock.advance(61)
    revived = KeyPool([_config()], store=DbHealthStore(), clock=clock)
    assert revived.available_count() == 1


def test_dead_keys_get_a_fresh_chance_after_restart():
    """Credentials are rotated and fixed between deploys, so a key that was dead
    in a previous process must not be permanently unusable in this one."""
    first = KeyPool([_config()], store=DbHealthStore())
    dead = first.acquire()
    first.report_auth_error(dead, "invalid api key")
    assert first.available_count() == 0

    revived = KeyPool([_config()], store=DbHealthStore())
    assert revived.available_count() == 1
    # The counters still carry over, so the dashboard keeps the history.
    assert revived.get(dead.entry_id).error_count == 1


def test_counters_accumulate_across_restarts():
    for _ in range(3):
        pool = KeyPool([_config()], store=DbHealthStore())
        pool.report_success(pool.acquire(), Usage(prompt_tokens=10, completion_tokens=5))

    with session_scope() as session:
        row = session.get(LLMKeyHealth, _config().entry_id)
        assert row.success_count == 3
        assert row.prompt_tokens == 30
        assert row.completion_tokens == 15


def test_stored_row_never_contains_the_api_key():
    secret = "gsk_supersecret_value_zzzz"
    pool = KeyPool([_config(secret)], store=DbHealthStore())
    pool.report_auth_error(pool.acquire(), "rejected")

    with session_scope() as session:
        row = session.get(LLMKeyHealth, _config(secret).entry_id)
        serialised = " ".join(
            str(getattr(row, column.name)) for column in LLMKeyHealth.__table__.columns
        )
        assert secret not in serialised


def test_long_error_messages_are_truncated():
    """A provider stack trace in an error body would otherwise bloat every row."""
    pool = KeyPool([_config()], store=DbHealthStore())
    pool.report_auth_error(pool.acquire(), "x" * 5000)

    with session_scope() as session:
        row = session.get(LLMKeyHealth, _config().entry_id)
        assert len(row.last_error) <= 500
