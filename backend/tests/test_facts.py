"""Tests for the per-session fact store.

Marked ``pg`` because ``app.agent.facts`` goes through ``session_scope()`` /
the real engine rather than an injectable session, so exercising it needs the
Postgres container (see ``test_health_store.py`` for the same reasoning).

Run with:  pytest -m pg
"""

from __future__ import annotations

import pytest

from app.agent import facts
from app.db.models import Session, SessionFact
from app.db.session import session_scope

pytestmark = pytest.mark.pg

#: Test session IDs are namespaced so a failed run is never mistaken for a
#: real conversation, and so cleanup can find exactly its own rows.
SESSION_A = "pytest-facts-session-a"
SESSION_B = "pytest-facts-session-b"


@pytest.fixture(autouse=True)
def clean_rows():
    def purge():
        with session_scope() as db:
            db.query(SessionFact).filter(SessionFact.session_id.in_([SESSION_A, SESSION_B])).delete(
                synchronize_session=False
            )
            db.query(Session).filter(Session.id.in_([SESSION_A, SESSION_B])).delete(
                synchronize_session=False
            )

    purge()
    with session_scope() as db:
        db.add(Session(id=SESSION_A))
        db.add(Session(id=SESSION_B))
    yield
    purge()


def test_set_then_get():
    assert facts.set_fact(SESSION_A, "full_name", "Ada Lovelace") is True
    assert facts.get_facts(SESSION_A) == {"full_name": "Ada Lovelace"}


def test_upsert_replaces_and_bumps_updated_at():
    facts.set_fact(SESSION_A, "year", "2")
    with session_scope() as db:
        row = (
            db.query(SessionFact)
            .filter(SessionFact.session_id == SESSION_A, SessionFact.key == "year")
            .one()
        )
        first_updated = row.updated_at

    facts.set_fact(SESSION_A, "year", "3")
    with session_scope() as db:
        row = (
            db.query(SessionFact)
            .filter(SessionFact.session_id == SESSION_A, SessionFact.key == "year")
            .one()
        )
        assert row.value == "3"
        assert row.updated_at >= first_updated

    # Still exactly one row for this (session, key) pair -- an upsert, not a
    # second insert racing the unique constraint.
    assert facts.get_facts(SESSION_A) == {"year": "3"}


def test_unknown_keys_are_ignored():
    assert facts.set_fact(SESSION_A, "favourite_colour", "blue") is False
    assert facts.get_facts(SESSION_A) == {}


def test_empty_or_whitespace_value_is_ignored():
    assert facts.set_fact(SESSION_A, "full_name", "   ") is False
    assert facts.set_fact(SESSION_A, "full_name", "") is False
    assert facts.get_facts(SESSION_A) == {}


@pytest.mark.parametrize(
    "raw",
    ["2", "2nd", "second", "2nd year", "II"],
)
def test_year_normalisation_accepts_equivalent_forms(raw):
    assert facts.set_fact(SESSION_A, "year", raw) is True
    assert facts.get_facts(SESSION_A) == {"year": "2"}
    facts.forget(SESSION_A, "year")


@pytest.mark.parametrize("raw", ["banana", "9"])
def test_year_normalisation_rejects_invalid_values(raw):
    assert facts.set_fact(SESSION_A, "year", raw) is False
    assert facts.get_facts(SESSION_A) == {}


def test_email_is_lowercased():
    assert facts.set_fact(SESSION_A, "email", "  Ada@Example.COM  ") is True
    assert facts.get_facts(SESSION_A) == {"email": "ada@example.com"}


def test_set_facts_returns_only_accepted_keys():
    accepted = facts.set_facts(
        SESSION_A,
        {"full_name": "Ada Lovelace", "email": "ada@example.com", "nonsense_key": "x"},
    )
    assert set(accepted) == {"full_name", "email"}
    assert facts.get_facts(SESSION_A) == {
        "full_name": "Ada Lovelace",
        "email": "ada@example.com",
    }


def test_forget_removes_one_fact():
    facts.set_facts(SESSION_A, {"full_name": "Ada Lovelace", "year": "2"})
    assert facts.forget(SESSION_A, "year") is True
    assert facts.get_facts(SESSION_A) == {"full_name": "Ada Lovelace"}
    # Forgetting again finds nothing left to remove.
    assert facts.forget(SESSION_A, "year") is False


def test_clear_removes_all_facts_for_session():
    facts.set_facts(SESSION_A, {"full_name": "Ada Lovelace", "year": "2"})
    assert facts.clear(SESSION_A) == 2
    assert facts.get_facts(SESSION_A) == {}


def test_missing_session_returns_empty_rather_than_raising():
    assert facts.get_facts("no-such-session") == {}
    assert facts.set_fact("no-such-session", "full_name", "Ghost") is False
    assert facts.clear("no-such-session") == 0
    assert facts.forget("no-such-session", "full_name") is False


def test_facts_are_scoped_per_session():
    facts.set_fact(SESSION_A, "full_name", "Ada Lovelace")
    facts.set_fact(SESSION_B, "full_name", "Grace Hopper")

    assert facts.get_facts(SESSION_A) == {"full_name": "Ada Lovelace"}
    assert facts.get_facts(SESSION_B) == {"full_name": "Grace Hopper"}
