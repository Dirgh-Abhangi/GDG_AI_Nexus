"""Read-only catalogue of the club's enumerable entities (teams, events, contacts).

Used to offer concrete options when a user's question is ambiguous -- "which
workshop did you mean?" -- by letting the caller look up what actually exists
rather than guessing at synonyms in a prompt.

Source of truth is the database (``Team``, ``Event``, ``Contact`` in
``app/db/models.py``), not ``app.kb.club_data``. The admin panel planned for
Phase 2 edits the database directly, so a catalogue built from the Python
literals in ``club_data`` would silently go stale the moment someone edited a
row through that panel; reading the DB keeps this catalogue always in sync
with whatever is actually seeded.

Like ``ChunkStore`` in ``app/kb/retriever.py``, the catalogue is loaded once
and cached at module scope. It changes when the database is reseeded (or, in
Phase 2, edited) -- not per request -- so re-querying it on every lookup would
be pure waste. Call ``refresh()`` after a reseed/edit to pick up the change.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import select

from app.db.models import Contact, Event, Team
from app.db.session import session_scope

# ---------------------------------------------------------------------------
# Public shape
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class CatalogItem:
    key: str  # chunk-id suffix, e.g. "genai_workshop"
    chunk_id: str  # e.g. "event.genai_workshop"
    label: str  # human name, e.g. "Intro to GenAI Workshop"
    detail: str  # short qualifier, e.g. "Sept 15, 2025 (upcoming)"


# ---------------------------------------------------------------------------
# Internal row shapes -- raw enough to filter/sort on fields (status, email)
# that don't belong on the public CatalogItem.
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _TeamRow:
    id: str
    name: str
    lead_name: str


@dataclass(frozen=True, slots=True)
class _EventRow:
    id: str
    name: str
    date: dt.date | None
    date_text: str
    status: str


@dataclass(frozen=True, slots=True)
class _ContactRow:
    id: str
    role: str
    name: str | None
    email: str | None


class _CatalogStore:
    """Loads the catalogue once and holds it. Rebuilt only on ``refresh()``."""

    def __init__(self) -> None:
        self._teams: list[_TeamRow] | None = None
        self._events: list[_EventRow] | None = None
        self._contacts: list[_ContactRow] | None = None

    def refresh(self) -> None:
        with session_scope() as session:
            team_rows = session.execute(select(Team).order_by(Team.sort_order)).scalars().all()
            event_rows = session.execute(select(Event)).scalars().all()
            contact_rows = (
                session.execute(select(Contact).order_by(Contact.sort_order)).scalars().all()
            )

        self._teams = [
            _TeamRow(id=team.id, name=team.name, lead_name=team.lead_name) for team in team_rows
        ]

        def _event_sort_key(event: Event) -> tuple[int, dt.date]:
            # Undated events sort after every dated one, deterministically.
            return (0, event.date) if event.date is not None else (1, dt.date.max)

        self._events = [
            _EventRow(
                id=event.id,
                name=event.name,
                date=event.date,
                date_text=event.date_text,
                status=event.status,
            )
            for event in sorted(event_rows, key=_event_sort_key)
        ]

        self._contacts = [
            _ContactRow(id=contact.id, role=contact.role, name=contact.name, email=contact.email)
            for contact in contact_rows
        ]

    def _ensure(self) -> None:
        if self._teams is None:
            self.refresh()

    @property
    def teams(self) -> list[_TeamRow]:
        self._ensure()
        assert self._teams is not None
        return self._teams

    @property
    def events(self) -> list[_EventRow]:
        self._ensure()
        assert self._events is not None
        return self._events

    @property
    def contacts(self) -> list[_ContactRow]:
        self._ensure()
        assert self._contacts is not None
        return self._contacts


_store: _CatalogStore | None = None


def _get_store() -> _CatalogStore:
    global _store
    if _store is None:
        _store = _CatalogStore()
    return _store


def refresh() -> None:
    """Force the catalogue to reload from the database on next access.

    Call after reseeding (or, once Phase 2 lands, after an admin edit) --
    the catalogue changes on reseed, not per request, so it is not reloaded
    automatically on every call the way a per-request read would be.
    """
    _get_store().refresh()


# ---------------------------------------------------------------------------
# Public accessors
# ---------------------------------------------------------------------------


def teams() -> list[CatalogItem]:
    return [
        CatalogItem(
            key=row.id,
            chunk_id=f"team.{row.id}",
            label=row.name,
            detail=f"led by {row.lead_name}",
        )
        for row in _get_store().teams
    ]


def events(*, upcoming_only: bool = False) -> list[CatalogItem]:
    rows = _get_store().events
    if upcoming_only:
        rows = [row for row in rows if row.status == "upcoming"]
    return [
        CatalogItem(
            key=row.id,
            chunk_id=f"event.{row.id}",
            label=row.name,
            detail=f"{row.date_text} ({row.status})",
        )
        for row in rows
    ]


def contacts(*, with_email_only: bool = False) -> list[CatalogItem]:
    rows = _get_store().contacts
    if with_email_only:
        rows = [row for row in rows if row.email is not None]

    items: list[CatalogItem] = []
    for row in rows:
        if row.email:
            # Naming the address explicitly in the label (not just the detail)
            # is what lets find("contact", "email") locate every contact that
            # actually has one -- see the module docstring.
            label = f"{row.role} email"
            detail = row.email
        else:
            label = row.name or row.role
            detail = "no email on file"
        items.append(
            CatalogItem(key=row.id, chunk_id=f"contact.{row.id}", label=label, detail=detail)
        )
    return items


_FAMILIES: dict[str, Callable[..., list[CatalogItem]]] = {
    "event": events,
    "team": teams,
    "contact": contacts,
}


def family(family_name: str, **kwargs: object) -> list[CatalogItem]:
    """Dispatch to ``events``/``teams``/``contacts`` by name.

    An unknown ``family_name`` raises ``ValueError`` rather than returning an
    empty list -- a typo'd family name is a caller bug, and failing loudly
    here is cheaper than a caller silently treating "no such family" the same
    as "that family happens to be empty right now".
    """
    try:
        fn = _FAMILIES[family_name]
    except KeyError:
        raise ValueError(f"unknown catalog family: {family_name!r}") from None
    return fn(**kwargs)


def find(family_name: str, term: str) -> list[CatalogItem]:
    """Items in ``family_name`` whose label contains ``term``, case-insensitively.

    This is the whole disambiguation mechanism: "the workshop" resolves to a
    single event, so the caller can answer silently; "the email" matches both
    contacts that have an email on file, so the caller has to ask which one.
    """
    needle = term.lower()
    return [item for item in family(family_name) if needle in item.label.lower()]
