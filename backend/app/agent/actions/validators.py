"""Slot validators.

Validation is deliberately deterministic and runs in Python, never in the prompt.
A model asked to "check the email is valid" will sometimes accept ``asdf`` and
sometimes reject a perfectly good address; a regex does neither.

Ambiguity and rejection are treated differently. A wrong value gets an
explanation; an *ambiguous* one raises ``SlotError`` carrying candidates, so the
assistant asks the user to choose rather than guessing which event they meant.
Guessing here would silently register someone for the wrong thing.
"""

from __future__ import annotations

import difflib
import re
from collections.abc import Mapping

from sqlalchemy import select

from app.agent.actions.types import SlotError, SlotValue
from app.db.models import Event, Registration
from app.db.session import session_scope

#: Pragmatic address check. Deliberately not RFC 5322: that grammar accepts
#: things no club member will ever type, and the cost of a false reject here is
#: a confused student, while a false accept is a registration nobody can reach.
_EMAIL = re.compile(r"^[^@\s]+@[^@\s.]+(\.[^@\s.]+)+$")

_YEAR_WORDS = {
    "1": 1,
    "1st": 1,
    "first": 1,
    "i": 1,
    "one": 1,
    "2": 2,
    "2nd": 2,
    "second": 2,
    "ii": 2,
    "two": 2,
    "3": 3,
    "3rd": 3,
    "third": 3,
    "iii": 3,
    "three": 3,
    "4": 4,
    "4th": 4,
    "fourth": 4,
    "iv": 4,
    "four": 4,
}


def nonempty(raw: str, filled: Mapping[str, object]) -> SlotValue:
    text = (raw or "").strip()
    if len(text) < 2:
        raise SlotError("I need a bit more than that.")
    return SlotValue(value=text, display=text)


def full_name(raw: str, filled: Mapping[str, object]) -> SlotValue:
    text = (raw or "").strip()
    if len(text) < 2 or not re.search(r"[A-Za-z]", text):
        raise SlotError("That doesn't look like a name. What should I put down?")
    return SlotValue(value=text, display=text)


def email(raw: str, filled: Mapping[str, object]) -> SlotValue:
    text = (raw or "").strip().lower()
    if not _EMAIL.match(text):
        raise SlotError(f"{raw!r} doesn't look like an email address.")
    return SlotValue(value=text, display=text)


def year(raw: str, filled: Mapping[str, object]) -> SlotValue:
    token = re.sub(r"[^a-z0-9]", "", (raw or "").strip().lower())
    token = re.sub(r"year$", "", token)
    resolved = _YEAR_WORDS.get(token)
    if resolved is None:
        raise SlotError("Which year are you in: 1st, 2nd, 3rd or 4th?")
    return SlotValue(value=resolved, display=f"{resolved}{_ordinal(resolved)} year")


def rating(raw: str, filled: Mapping[str, object]) -> SlotValue:
    match = re.search(r"[1-5]", str(raw or ""))
    if not match:
        raise SlotError("Please give a rating from 1 to 5.")
    number = int(match.group())
    return SlotValue(value=number, display=f"{number}/5")


def one_of(*allowed: str, label: str = "option") -> object:
    """Build a validator accepting only the given values, case-insensitively."""
    lowered = {value.lower(): value for value in allowed}

    def _validate(raw: str, filled: Mapping[str, object]) -> SlotValue:
        text = (raw or "").strip().lower()
        if text in lowered:
            canonical = lowered[text]
            return SlotValue(value=canonical, display=canonical)
        close = difflib.get_close_matches(text, lowered.keys(), n=3, cutoff=0.7)
        raise SlotError(
            f"I didn't recognise that {label}.",
            candidates=[lowered[c] for c in close] or list(allowed),
        )

    return _validate


def event_exists_and_upcoming(raw: str, filled: Mapping[str, object]) -> SlotValue:
    """Resolve free text to exactly one upcoming event.

    Never resolves an ambiguous reference by picking the best score -- registering
    someone for the wrong event is worse than one extra question.
    """
    text = (raw or "").strip().lower()
    if not text:
        raise SlotError("Which event did you have in mind?")

    with session_scope() as session:
        rows = [
            (row.id, row.name, row.status, row.date_text)
            for row in session.scalars(select(Event).order_by(Event.sort_order))
        ]

    if not rows:  # pragma: no cover - empty database
        raise SlotError("I don't have any events on file yet.")

    upcoming = [row for row in rows if row[2] == "upcoming"]
    names = {row[1].lower(): row for row in rows}

    exact = names.get(text)
    matches = [exact] if exact else [row for row in rows if text in row[1].lower()]

    if not matches:
        # Fall back to fuzzy matching so a typo or a partial name still lands.
        close = difflib.get_close_matches(text, list(names), n=3, cutoff=0.6)
        matches = [names[name] for name in close]

    if not matches:
        raise SlotError(
            "I couldn't find an event by that name.",
            candidates=[row[1] for row in upcoming],
        )
    if len(matches) > 1:
        raise SlotError(
            "There's more than one event that could be.",
            candidates=[row[1] for row in matches],
        )

    event_id, event_name, status, date_text = matches[0]
    if status != "upcoming":
        raise SlotError(
            f"{event_name} already took place on {date_text}, so registration is closed.",
            candidates=[row[1] for row in upcoming],
        )
    return SlotValue(value=event_id, display=event_name)


def sniff_event(message: str) -> str | None:
    """Find an event named in the message, without asking a model.

    "Register me for the GenAI workshop" already contains the answer. Matching it
    here costs nothing, cannot be starved by a token budget, and cannot come back
    empty because the model spent its allowance reasoning.
    """
    text = (message or "").lower()
    if not text:
        return None

    with session_scope() as session:
        names = [row.name for row in session.scalars(select(Event).order_by(Event.sort_order))]

    # Longest first, so "Intro to GenAI Workshop" wins over a bare "workshop".
    hits = [name for name in sorted(names, key=len, reverse=True) if name.lower() in text]
    if hits:
        return hits[0]

    # Fall back to a distinctive word from each name, which is how people
    # actually refer to them: "genai", "hackfest", "cyberctf".
    for name in sorted(names, key=len, reverse=True):
        for word in name.split():
            token = re.sub(r"[^a-z0-9]", "", word.lower())
            if len(token) >= 6 and token in re.sub(r"[^a-z0-9]", "", text):
                return name
    return None


def sniff_email(message: str) -> str | None:
    match = re.search(r"[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+", message or "")
    return match.group(0) if match else None


def not_already_registered(raw: str, filled: Mapping[str, object]) -> SlotValue:
    """Contextual check: the email is only a duplicate *for a given event*.

    Runs as the email slot's validator so the clash surfaces while collecting,
    rather than as a database integrity error at execution time.
    """
    validated = email(raw, filled)
    event_id = filled.get("event")
    if not event_id:
        return validated

    with session_scope() as session:
        existing = session.scalar(
            select(Registration).where(
                Registration.event_id == str(event_id),
                Registration.email == validated.value,
            )
        )
        event_name = session.get(Event, str(event_id))
        label = event_name.name if event_name else str(event_id)

    if existing is not None:
        raise SlotError(
            f"{validated.value} is already registered for {label} "
            f"(reference #{existing.id}). Use a different address, or ask me to "
            "check your registration status."
        )
    return validated


def _ordinal(number: int) -> str:
    return {1: "st", 2: "nd", 3: "rd"}.get(number, "th")
