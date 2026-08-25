"""Per-session fact store.

When a user volunteers something about themselves ("I'm in 2nd year", "my
email is x@y.com") the assistant should remember it for the rest of the
session -- both to personalise answers ("yes, you're eligible") and to
pre-fill agentic-action slots, so a later event registration never re-asks
what the user already said.

Facts are extracted by an LLM reading free text, which means the *keys* it
proposes are not trustworthy: a chatty model asked to "pull out anything
useful" will happily invent keys. ``KNOWN_FACT_KEYS`` is the allowlist that
keeps this a small, predictable user profile instead of an unbounded
key-value dump, mirroring the ``EmbeddingUnavailable``-style "one failure
mode, handled once" philosophy used elsewhere in this codebase -- here the
one failure mode is "an unrecognised key", and it is handled once, at write
time, by silently dropping it.

Every function tolerates a missing or unreachable database: facts are a
nice-to-have layer on top of the conversation, not a dependency the turn can
fail on, so all DB work is wrapped and any exception is logged and
swallowed -- the same treatment ``CachingEmbedder`` gives its cache in
``app/llm/embeddings.py``.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping

from sqlalchemy.exc import IntegrityError

from app.db.models import SessionFact
from app.db.session import session_scope

logger = logging.getLogger(__name__)

#: Facts the assistant knows how to use. Anything else is ignored rather than
#: stored, so a chatty model cannot fill the table with noise.
KNOWN_FACT_KEYS: frozenset[str] = frozenset(
    {"full_name", "email", "year", "team_interest", "phone"}
)

#: Valid ``source`` values, kept in sync with the DB check constraint so a
#: bad caller fails loudly here rather than as an opaque IntegrityError.
_VALID_SOURCES = frozenset({"volunteered", "collected", "inferred"})

#: Maps a spelled-out or ordinal year to its digit. "2nd year", "second year",
#: "II" and "2" all mean the same fact, and slots/answers both need that
#: single comparable form -- otherwise "2nd year" and "2" would silently
#: become two different facts about the same person.
_YEAR_WORDS: dict[str, str] = {
    "1": "1",
    "first": "1",
    "i": "1",
    "2": "2",
    "second": "2",
    "ii": "2",
    "3": "3",
    "third": "3",
    "iii": "3",
    "4": "4",
    "fourth": "4",
    "iv": "4",
}


def normalise_year(raw: str) -> str | None:
    """Reduce a free-text year mention to a single digit "1".."4".

    The club's eligibility rule is 1st-3rd year, but 4th year is still a
    valid fact to remember (e.g. to explain why someone is not eligible), so
    the range accepted here is 1-4 and it is left to the caller to decide
    what to do with a 4. Anything outside that range, or not recognisable as
    a year at all, returns ``None`` so the caller can skip storing it.
    """
    text = raw.strip().lower()
    # Strip a trailing "year"/"yr" and any ordinal suffix so "2nd year",
    # "2nd", "2 year" and "2" all reduce to the same lookup key.
    text = re.sub(r"\byears?\b|\byrs?\b", "", text).strip()
    text = re.sub(r"^(\d+)(st|nd|rd|th)$", r"\1", text)
    return _YEAR_WORDS.get(text)


def _normalise_value(key: str, value: str) -> str | None:
    """Apply per-key normalisation, then the shared strip/truncate/empty rule.

    Returns ``None`` if the value should not be stored at all.
    """
    if key == "year":
        return normalise_year(value)
    if key == "email":
        # Lowercase and strip only. Validating the address is the action
        # layer's job -- rejecting it here would silently drop a fact the
        # user did give, rather than letting the layer that actually needs a
        # valid email decide what "invalid" means.
        value = value.strip().lower()
    else:
        value = value.strip()
    if not value:
        return None
    return value[:500]


def get_facts(session_id: str) -> dict[str, str]:
    """Return all known facts for a session as ``{key: value}``.

    An empty dict on a missing session or a DB error -- callers use this to
    personalise a turn, and a lookup failure should degrade to "nothing
    known yet", not blow up the turn.
    """
    try:
        with session_scope() as db:
            rows = db.query(SessionFact).filter(SessionFact.session_id == session_id).all()
            return {row.key: row.value for row in rows}
    except Exception:
        logger.exception("session facts lookup failed for session %s", session_id)
        return {}


def set_fact(session_id: str, key: str, value: str, *, source: str = "volunteered") -> bool:
    """Upsert one fact. Returns whether it was stored.

    A later value replaces an earlier one -- people correct themselves
    ("actually I'm in 3rd year") -- and the replace refreshes ``updated_at``
    via the model's ``onupdate``.
    """
    if key not in KNOWN_FACT_KEYS:
        logger.debug("ignoring unknown fact key %r for session %s", key, session_id)
        return False
    if source not in _VALID_SOURCES:
        logger.debug("ignoring fact %r with invalid source %r", key, source)
        return False

    normalised = _normalise_value(key, value)
    if normalised is None:
        logger.debug("ignoring empty/unrecognised value for fact %r: %r", key, value)
        return False

    try:
        with session_scope() as db:
            row = (
                db.query(SessionFact)
                .filter(SessionFact.session_id == session_id, SessionFact.key == key)
                .one_or_none()
            )
            if row is None:
                db.add(SessionFact(session_id=session_id, key=key, value=normalised, source=source))
            else:
                row.value = normalised
                row.source = source
        return True
    except IntegrityError:
        # Missing session (FK violation) or a concurrent insert race on the
        # same (session_id, key). Either way this fact did not get stored.
        logger.debug(
            "session fact upsert failed for session %s (missing session or race)", session_id
        )
        return False
    except Exception:
        logger.exception("session fact upsert failed for session %s key %s", session_id, key)
        return False


def set_facts(
    session_id: str, values: Mapping[str, str], *, source: str = "volunteered"
) -> list[str]:
    """Upsert several facts at once. Returns the keys actually accepted."""
    accepted = []
    for key, value in values.items():
        if set_fact(session_id, key, value, source=source):
            accepted.append(key)
    return accepted


def forget(session_id: str, key: str) -> bool:
    """Delete one fact. Returns whether a row was removed."""
    try:
        with session_scope() as db:
            deleted = (
                db.query(SessionFact)
                .filter(SessionFact.session_id == session_id, SessionFact.key == key)
                .delete()
            )
        return deleted > 0
    except Exception:
        logger.exception("forgetting fact %r failed for session %s", key, session_id)
        return False


def clear(session_id: str) -> int:
    """Delete all facts for a session. Returns the number of rows removed."""
    try:
        with session_scope() as db:
            deleted = db.query(SessionFact).filter(SessionFact.session_id == session_id).delete()
        return deleted
    except Exception:
        logger.exception("clearing facts failed for session %s", session_id)
        return 0
