"""Tests for the read-only entity catalogue (app/kb/catalog.py).

Marked ``pg`` because the catalogue reads the seeded database (Team, Event,
Contact) through ``session_scope()``, exactly like the pg-marked tests in
``test_retrieval.py`` and ``test_health_store.py``.

Run with:  pytest tests/test_catalog.py -m pg -q
"""

from __future__ import annotations

import pytest
from sqlalchemy import delete

from app.db.models import Event
from app.db.session import session_scope
from app.kb import catalog

pytestmark = pytest.mark.pg

#: Chronological order of the seeded, dated events (all six currently have a
#: date). Used to assert ordering without hard-coding the whole catalogue.
DATED_EVENT_ORDER = [
    "flutter_forward",  # Aug 30, 2025
    "genai_workshop",  # Sept 15, 2025
    "cloud_study_jam",  # Sept 20, 2025
    "design_thinking",  # Sept 25, 2025
    "hackfest_2025",  # Oct 10, 2025
    "cyberctf",  # Nov 5, 2025
]

_UNDATED_EVENT_ID = "pytest.catalog_undated_event"


@pytest.fixture(autouse=True)
def _clean_slate():
    """Every test starts and ends against the real seeded catalogue."""
    catalog.refresh()
    yield
    with session_scope() as session:
        session.execute(delete(Event).where(Event.id == _UNDATED_EVENT_ID))
    catalog.refresh()


# --- events -----------------------------------------------------------------


def test_events_are_sorted_by_date():
    ids = [item.key for item in catalog.events()]
    dated_only = [key for key in ids if key in DATED_EVENT_ORDER]
    assert dated_only == DATED_EVENT_ORDER


def test_events_sort_undated_last():
    with session_scope() as session:
        session.add(
            Event(
                id=_UNDATED_EVENT_ID,
                name="Undated Test Event",
                date=None,
                date_text="TBD",
                status="upcoming",
                sort_order=999,
            )
        )
    catalog.refresh()

    items = catalog.events()
    assert items[-1].key == _UNDATED_EVENT_ID


def test_events_upcoming_only_excludes_completed():
    all_keys = {item.key for item in catalog.events()}
    upcoming_keys = {item.key for item in catalog.events(upcoming_only=True)}

    assert "flutter_forward" in all_keys  # the one completed event
    assert "flutter_forward" not in upcoming_keys
    assert upcoming_keys < all_keys
    assert upcoming_keys  # not vacuously true


# --- teams --------------------------------------------------------------


def test_teams_are_sorted_by_sort_order():
    labels = [item.label for item in catalog.teams()]
    assert labels == ["AIML", "Web Dev", "App Dev", "Cloud", "Cybersecurity", "Design"]


# --- contacts -----------------------------------------------------------


def test_contacts_with_email_only_excludes_vp_and_tech_head():
    keys = {item.key for item in catalog.contacts(with_email_only=True)}
    assert keys == {"president", "general"}
    assert "vp" not in keys
    assert "tech_head" not in keys


def test_contacts_without_filter_includes_all_four():
    keys = {item.key for item in catalog.contacts()}
    assert keys == {"president", "vp", "tech_head", "general"}


# --- find -----------------------------------------------------------------


def test_find_matches_case_insensitively():
    lower = [item.key for item in catalog.find("team", "aiml")]
    upper = [item.key for item in catalog.find("team", "AIML")]
    mixed = [item.key for item in catalog.find("team", "AiMl")]
    assert lower == upper == mixed == ["aiml"]


def test_find_workshop_returns_exactly_one_event():
    matches = catalog.find("event", "workshop")
    assert len(matches) == 1
    assert matches[0].key == "genai_workshop"


def test_find_email_returns_both_contacts_that_have_one():
    matches = catalog.find("contact", "email")
    assert {item.key for item in matches} == {"president", "general"}


def test_find_with_no_match_returns_empty_list():
    assert catalog.find("team", "nonexistent-team-name") == []


# --- family dispatch ------------------------------------------------------


def test_family_dispatches_to_the_matching_function():
    assert [i.key for i in catalog.family("team")] == [i.key for i in catalog.teams()]
    assert [i.key for i in catalog.family("event", upcoming_only=True)] == [
        i.key for i in catalog.events(upcoming_only=True)
    ]
    assert [i.key for i in catalog.family("contact", with_email_only=True)] == [
        i.key for i in catalog.contacts(with_email_only=True)
    ]


def test_unknown_family_name_raises_value_error():
    """Design choice: an unknown family is a caller bug, so it raises rather
    than silently returning []."""
    with pytest.raises(ValueError):
        catalog.family("nonexistent")


def test_find_with_unknown_family_also_raises_value_error():
    with pytest.raises(ValueError):
        catalog.find("nonexistent", "term")
