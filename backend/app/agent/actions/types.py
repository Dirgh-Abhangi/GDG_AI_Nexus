"""Declarative shapes for agentic actions and clarifications.

An action is *data*: a list of slots, a validator per slot, and a function to run
once every slot is filled. The state machine in ``machine.py`` interprets that
data. Nothing about which slots are still missing is ever decided by the model --
it is read off the pending row -- because conversational form filling breaks
precisely when the model is asked to remember what it has already collected.

The same machinery serves clarification on the information path. "Which workshop
did you mean?" is a one-slot collection whose execute step resumes the original
question, and reusing the engine means both paths get cancel handling, validation
and re-asking for free.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)

#: State values, mirroring the CHECK constraint on ``pending_actions.state``.
STATE_COLLECTING = "collecting"
STATE_AWAITING_CONFIRMATION = "awaiting_confirmation"
STATE_COMPLETED = "completed"
STATE_CANCELLED = "cancelled"


class SlotError(ValueError):
    """A slot value was supplied but is not acceptable.

    ``candidates`` carries the near-misses when the value was ambiguous rather
    than wrong, so the assistant can ask the user to choose instead of simply
    rejecting what they said.
    """

    def __init__(self, message: str, candidates: Sequence[str] | None = None) -> None:
        super().__init__(message)
        self.candidates: list[str] = list(candidates or ())


@dataclass(frozen=True, slots=True)
class SlotValue:
    """A validated value plus how to show it back to the user."""

    value: Any
    display: str


#: A validator receives the raw string and the slots filled so far, and returns a
#: SlotValue or raises SlotError. It gets the filled slots because some checks are
#: contextual -- a duplicate registration depends on both event and email.
Validator = Callable[[str, Mapping[str, Any]], SlotValue]


@dataclass(frozen=True, slots=True)
class Slot:
    name: str
    #: The question asked when this slot is missing. Written as a full sentence,
    #: because it is sent to the user verbatim rather than templated.
    prompt: str
    #: Short field name for the form the user watches fill in. The prompt is a
    #: sentence ("What's the best email address for you?"); a form row needs a
    #: noun ("Email").
    label: str = ""
    #: Told to the extraction model so it knows what to look for.
    description: str = ""
    validator: Validator | None = None
    #: Deterministic extractor tried *before* the model. When the value is
    #: already present verbatim in the message -- an event name, an email address
    #: -- matching it in code is both cheaper and more reliable than asking a
    #: model to copy it out, and it removes a whole class of "the model returned
    #: nothing" stalls.
    sniff: Callable[[str], str | None] | None = None
    optional: bool = False
    #: Fixed choices for this slot, surfaced to the UI as buttons the moment the
    #: question is asked. Without them a "which one did you mean?" prompt makes
    #: the user retype a name the validator will then have to match.
    options: tuple[str, ...] = ()
    #: Choices that can only be known at ask time because they come from the
    #: database -- which events are still upcoming, say. Declaring those as a
    #: static tuple would mean querying at import, and would go stale the moment
    #: an event passed or the catalogue was reseeded.
    choices: Callable[[], Sequence[str]] | None = None
    #: Session-fact key to pre-fill from, so the assistant never re-asks
    #: something the user already volunteered earlier in the conversation.
    fact_key: str | None = None
    #: Whether a successful value should be remembered for later actions.
    remember: bool = True

    def option_list(self) -> list[str]:
        """The choices to offer right now, static or looked up.

        A lookup failure returns nothing rather than raising: buttons are a
        convenience, and losing them should never take the question down with
        them -- the user can still type the answer.
        """
        if self.options:
            return list(self.options)
        if self.choices is None:
            return []
        try:
            return list(self.choices())
        except Exception:  # noqa: BLE001 - buttons are optional, the question is not
            logger.warning("choices lookup failed for slot %r", self.name, exc_info=True)
            return []


@dataclass(frozen=True, slots=True)
class ActionOutcome:
    reply: str
    result_ref: str | None = None
    status: str = "completed"
    #: Set by clarifications: the disambiguated question to send back through
    #: retrieval, so the user gets their original answer rather than only a
    #: confirmation that we understood them.
    resume_query: str | None = None


#: Executors receive (session_id, validated slot values).
Executor = Callable[[str, Mapping[str, Any]], ActionOutcome]


@dataclass(frozen=True, slots=True)
class Action:
    name: str
    description: str
    slots: tuple[Slot, ...]
    execute: Executor
    #: Confirmation is **on by default**. An action writes to the database, and
    #: soon may take a payment, so skipping the check has to be a deliberate,
    #: visible decision at the definition site rather than an omission.
    confirm: bool = True
    #: Rendered with the filled slots to build the confirmation question.
    confirm_template: str | None = None
    #: Clarifications resume an interrupted question instead of performing work.
    is_clarification: bool = False

    @property
    def title(self) -> str:
        """Human name for the form header."""
        return self.name.replace("_", " ").title()

    def slot(self, name: str) -> Slot | None:
        return next((slot for slot in self.slots if slot.name == name), None)

    def missing(self, filled: Mapping[str, Any]) -> list[Slot]:
        return [
            slot for slot in self.slots if not slot.optional and filled.get(slot.name) in (None, "")
        ]


@dataclass(slots=True)
class ActionTurn:
    """What one step of the machine produced."""

    reply: str
    action_name: str
    state: str
    filled: dict[str, Any] = field(default_factory=dict)
    #: Human-readable version of each filled value ("Intro to GenAI Workshop",
    #: "2nd year") rather than the stored one ("genai_workshop", 2).
    display: dict[str, str] = field(default_factory=dict)
    missing: list[str] = field(default_factory=list)
    #: The field this turn asked about, so the form can highlight it.
    asked: str | None = None
    completed: bool = False
    cancelled: bool = False
    result_ref: str | None = None
    #: Set by a clarification once resolved: the refined question to send back
    #: through retrieval and grounded answering.
    resume_query: str | None = None
    #: True when ``resume_query`` is a question asked *during* a form rather than
    #: a resolved clarification. The difference matters to the caller: a
    #: clarification is over, so its pending row is gone, while a deferred
    #: question leaves the form open and its outstanding prompt still to repeat.
    deferred: bool = False
    #: Options offered to the user this turn, so the UI can render buttons
    #: rather than making them type an exact name.
    options: list[str] = field(default_factory=list)
