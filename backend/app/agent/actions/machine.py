"""The slot-filling state machine.

Drives both agentic actions and information-path clarifications, because both are
the same shape: ask for what is missing, hold the state, resume when the user
replies.

The division of labour is the point. The model only ever *extracts candidate
values from the latest message*. What is still missing, whether a value is
acceptable, whether to confirm, and whether to execute are all decided here,
against a row in ``pending_actions``. Conversational form filling fails when the
model is asked to track its own progress; giving it one narrow job it is good at
removes that failure mode.

Two safety properties are deliberate:

* An **ambiguous confirmation never executes**. "maybe" or "hmm" re-asks. Only an
  explicit yes proceeds, because the alternative is writing a row the user did
  not agree to.
* Extraction is scoped to the slots **currently missing**. Handing the model the
  full slot list invites it to revise values already confirmed.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel, Field

from app.agent.actions.types import (
    STATE_AWAITING_CONFIRMATION,
    STATE_COLLECTING,
    Action,
    ActionTurn,
    Slot,
    SlotError,
)
from app.db.models import ActionLog, PendingAction
from app.db.session import session_scope
from app.llm.client import LLMClient
from app.llm.types import LLMError

logger = logging.getLogger(__name__)

CANCEL = re.compile(
    r"\b(cancel|never\s*mind|nevermind|nvm|forget it|stop|quit|abort|no thanks)\b", re.I
)
AFFIRM = re.compile(
    r"^\s*(y|yes|yeah|yep|yup|sure|ok|okay|confirm|confirmed|correct|right|"
    r"do it|go ahead|please do|sounds good|that'?s right)\b",
    re.I,
)
DENY = re.compile(r"^\s*(n|no|nope|nah|don'?t|do not|wait|hold on|change|wrong)\b", re.I)

#: Openers that make a message a question rather than an answer to one.
_INTERROGATIVE = re.compile(
    r"^\s*(what|when|where|who|whom|whose|why|how|which|"
    r"can|could|would|will|should|do|does|did|is|are|was|were|"
    r"tell me|remind me|explain)\b",
    re.I,
)

#: Leading filler, stripped before the interrogative test so "um, actually,
#: when is it?" is still recognised as the question it is.
_FILLER = re.compile(r"^\s*(um+|uh+|hmm+|ok|okay|so|well|hey|wait|actually|sorry)\b[,\s]*", re.I)


def looks_like_an_answer(message: str) -> bool:
    """Is this message plausibly the answer to the question we just asked?

    The machine falls back to treating a whole message as the answer to the
    outstanding slot whenever extraction comes back empty, which is what stops a
    flaky extraction call re-asking the same question forever. Applied without
    this guard it also does something much worse: asked "what name should I put
    on the registration?", a user who replies "wait, when is that workshop?"
    gets that sentence stored as their name and written to a real row.
    """
    text = (message or "").strip()
    if not text:
        return False
    if text.endswith("?"):
        return False
    return not _INTERROGATIVE.match(_FILLER.sub("", text))


class SlotExtraction(BaseModel):
    """What the model is allowed to return: values for the asked-for slots only."""

    values: dict[str, str] = Field(default_factory=dict)


def load_pending(session_id: str) -> tuple[str, dict, str] | None:
    with session_scope() as session:
        row = session.query(PendingAction).filter_by(session_id=session_id).one_or_none()
        if row is None:
            return None
        return row.action_name, dict(row.slots or {}), row.state


def save_pending(session_id: str, action_name: str, payload: dict, state: str) -> None:
    with session_scope() as session:
        row = session.query(PendingAction).filter_by(session_id=session_id).one_or_none()
        if row is None:
            row = PendingAction(session_id=session_id, action_name=action_name)
            session.add(row)
        row.action_name = action_name
        row.slots = payload
        row.state = state


def clear_pending(session_id: str) -> None:
    with session_scope() as session:
        session.query(PendingAction).filter_by(session_id=session_id).delete()


def _empty_payload() -> dict:
    return {"values": {}, "display": {}, "asked": None, "meta": {}}


def has_pending(session_id: str) -> str | None:
    """Return the pending action name for this session, if any."""
    loaded = load_pending(session_id)
    return loaded[0] if loaded else None


def _confirmation_text(action: Action, payload: dict) -> str:
    display = payload.get("display", {})
    if action.confirm_template:
        try:
            return action.confirm_template.format(**display)
        except KeyError:  # pragma: no cover - template/slot mismatch
            logger.warning("confirm_template for %s referenced a missing slot", action.name)
    summary = ", ".join(f"{name}: {value}" for name, value in display.items())
    return f"Just to confirm: {summary}. Shall I go ahead?"


async def _extract(
    client: LLMClient, message: str, missing: list[Slot], action: Action
) -> dict[str, str]:
    """Ask the model only for the slots still outstanding."""
    if not missing:
        return {}

    described = "\n".join(f"- {slot.name}: {slot.description or slot.prompt}" for slot in missing)
    try:
        structured = await client.complete_json(
            [
                {
                    "role": "system",
                    "content": (
                        "You extract field values from a user's message for a club "
                        'assistant. Return JSON: {"values": {"field": "value"}}. '
                        "Include a field ONLY if the message actually supplies it. "
                        "Never invent or infer values that are not stated. "
                        "Omit anything you are unsure about."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"Task: {action.description}\n\n"
                        f"Fields still needed:\n{described}\n\n"
                        f"User message:\n{message}\n\nReturn the JSON object."
                    ),
                },
            ],
            SlotExtraction,
            fast=True,
            temperature=0.0,
            max_tokens=400,
        )
    except LLMError as exc:
        logger.warning("slot extraction failed: %s", exc)
        return {}

    return {
        name: value
        for name, value in structured.data.values.items()
        if action.slot(name) is not None and str(value).strip()
    }


def _apply(
    action: Action,
    payload: dict,
    candidates: Mapping[str, str],
    *,
    stop_on_error: bool = True,
) -> tuple[str | None, list[str]]:
    """Validate and store candidate values. Returns the first error and options.

    ``stop_on_error`` separates the two callers. Values read out of one user
    message are a single act: the first thing wrong with it is the thing to say,
    and accepting the rest half-commits a message the user is about to rephrase.
    Values pre-filled from remembered facts are independent of one another, so
    abandoning that batch at the first failure loses good facts to an unrelated
    bad one -- a remembered email clashing with an existing registration used to
    discard the remembered year and team alongside it, and the user was asked to
    retype what their profile already knew.
    """
    values = payload.setdefault("values", {})
    display = payload.setdefault("display", {})
    error: str | None = None
    options: list[str] = []

    for name, raw in candidates.items():
        slot = action.slot(name)
        if slot is None or name in values:
            continue
        if slot.validator is None:
            values[name] = str(raw).strip()
            display[name] = str(raw).strip()
            continue
        try:
            validated = slot.validator(str(raw), values)
        except SlotError as exc:
            if stop_on_error:
                return str(exc), exc.candidates
            if error is None:
                error, options = str(exc), list(exc.candidates)
            continue
        values[name] = validated.value
        display[name] = validated.display
    return error, options


def _remember(session_id: str, action: Action, values: Mapping[str, Any]) -> None:
    from app.agent import facts

    payload = {
        slot.fact_key: str(values[slot.name])
        for slot in action.slots
        if slot.remember and slot.fact_key and values.get(slot.name) not in (None, "")
    }
    if payload:
        facts.set_facts(session_id, payload, source="collected")


def _prefill(session_id: str, action: Action, payload: dict) -> tuple[str | None, list[str]]:
    """Seed slots from facts the user already volunteered this session.

    Pre-filled values go through the same validators as typed ones, and the
    result is returned rather than swallowed. A remembered address that clashes
    with an existing registration has to surface as a message, not be silently
    accepted into a row the unique constraint will then reject.
    """
    from app.agent import facts

    known = facts.get_facts(session_id)
    if not known:
        return None, []
    candidates = {
        slot.name: known[slot.fact_key]
        for slot in action.slots
        if slot.fact_key and slot.fact_key in known and slot.name not in payload["values"]
    }
    if not candidates:
        return None, []
    return _apply(action, payload, candidates, stop_on_error=False)


def _execute(session_id: str, action: Action, payload: dict) -> ActionTurn:
    values = payload.get("values", {})
    try:
        outcome = action.execute(session_id, values)
        status = outcome.status
        error = None
    except Exception as exc:  # noqa: BLE001 - surfaced to the user, logged below
        logger.exception("action %s failed during execution", action.name)
        outcome = None
        status = "failed"
        error = str(exc)

    with session_scope() as session:
        session.add(
            ActionLog(
                session_id=session_id,
                action_name=action.name,
                status=status,
                payload={key: str(value) for key, value in values.items()},
                result_ref=outcome.result_ref if outcome else None,
                error=error,
            )
        )

    clear_pending(session_id)

    if outcome is None:
        return ActionTurn(
            reply=(
                "Something went wrong while saving that, and I'd rather not "
                "pretend it worked. Please try again, or email info@gdgoncampus.com."
            ),
            action_name=action.name,
            state="failed",
            filled=dict(values),
        )

    _remember(session_id, action, values)
    return ActionTurn(
        reply=outcome.reply,
        action_name=action.name,
        state=status,
        filled=dict(values),
        display=dict(payload.get("display", {})),
        completed=True,
        result_ref=outcome.result_ref,
        resume_query=outcome.resume_query,
    )


async def _revise(
    client: LLMClient, action: Action, payload: dict, message: str
) -> tuple[bool, str | None, list[str]]:
    """Try to read a correction to an already-filled slot out of ``message``.

    Extraction normally scopes itself to the slots still missing, precisely so a
    chatty model cannot overwrite what is already settled. At the confirmation
    step that scoping is wrong: the user is looking at a summary and the only
    thing left to say about it, short of yes or no, is what to change.

    A revision never executes. It re-opens the form and asks again, so a
    misread correction costs one more confirmation rather than a wrong row.
    """
    filled = [slot for slot in action.slots if slot.name in payload["values"]]
    if not filled:
        return False, None, []

    found = await _extract(client, message, filled, action)
    values, display = payload["values"], payload.get("display", {})
    changed = {
        name: str(value).strip()
        for name, value in found.items()
        if str(value or "").strip()
        and str(value).strip().casefold()
        != str(display.get(name, values.get(name, ""))).strip().casefold()
    }
    if not changed:
        return False, None, []

    # Clear first: _apply refuses to overwrite a slot that already has a value.
    for name in changed:
        values.pop(name, None)
        display.pop(name, None)

    error, options = _apply(action, payload, changed)
    return True, error, options


def _after_revision(
    session_id: str, action: Action, payload: dict, error: str | None, options: list[str]
) -> ActionTurn:
    """Re-ask after a correction: the error, the next gap, or a fresh summary."""
    missing = action.missing(payload["values"])

    if error:
        save_pending(session_id, action.name, payload, STATE_COLLECTING)
        reply = f"{error} Did you mean: {', '.join(options)}?" if options else error
        return ActionTurn(
            reply=reply,
            action_name=action.name,
            state=STATE_COLLECTING,
            filled=dict(payload["values"]),
            display=dict(payload.get("display", {})),
            missing=[slot.name for slot in missing],
            asked=payload.get("asked"),
            options=options,
        )

    if missing:
        nxt = missing[0]
        payload["asked"] = nxt.name
        save_pending(session_id, action.name, payload, STATE_COLLECTING)
        return ActionTurn(
            reply=nxt.prompt,
            action_name=action.name,
            state=STATE_COLLECTING,
            filled=dict(payload["values"]),
            display=dict(payload.get("display", {})),
            missing=[slot.name for slot in missing],
            asked=nxt.name,
            options=nxt.option_list(),
        )

    payload["asked"] = None
    save_pending(session_id, action.name, payload, STATE_AWAITING_CONFIRMATION)
    return ActionTurn(
        reply=f"Updated. {_confirmation_text(action, payload)}",
        action_name=action.name,
        state=STATE_AWAITING_CONFIRMATION,
        filled=dict(payload["values"]),
        display=dict(payload.get("display", {})),
        options=["Yes", "No"],
    )


def _defer(session_id: str, action: Action, payload: dict, message: str, state: str) -> ActionTurn:
    """Hold the form open and hand the message off to be answered.

    ``reply`` carries the outstanding prompt rather than an answer, because the
    caller appends it after whatever the knowledge base comes back with. The
    user gets their answer and the question they were on, in one turn, and the
    pending row is deliberately left untouched.
    """
    save_pending(session_id, action.name, payload, state)

    if state == STATE_AWAITING_CONFIRMATION:
        prompt, options = _confirmation_text(action, payload), ["Yes", "No"]
    else:
        slot = action.slot(payload.get("asked") or "")
        prompt = slot.prompt if slot else ""
        options = slot.option_list() if slot else []

    missing = action.missing(payload["values"])
    return ActionTurn(
        reply=prompt,
        action_name=action.name,
        state=state,
        filled=dict(payload["values"]),
        display=dict(payload.get("display", {})),
        missing=[slot.name for slot in missing],
        asked=payload.get("asked"),
        options=options,
        resume_query=message,
        deferred=True,
    )


def _cancelled(action_name: str) -> ActionTurn:
    return ActionTurn(
        reply="No problem, I've cancelled that. Anything else I can help with?",
        action_name=action_name,
        state="cancelled",
        cancelled=True,
    )


async def step(
    session_id: str,
    action: Action,
    message: str,
    *,
    client: LLMClient,
    meta: Mapping[str, Any] | None = None,
) -> ActionTurn:
    """Advance the pending action by one user message."""
    loaded = load_pending(session_id)
    if loaded and loaded[0] == action.name:
        _, payload, state = loaded
        fresh = False
    else:
        payload, state, fresh = _empty_payload(), STATE_COLLECTING, True
        if meta:
            payload["meta"] = dict(meta)

    payload.setdefault("values", {})
    payload.setdefault("display", {})
    payload.setdefault("meta", {})

    if CANCEL.search(message or ""):
        clear_pending(session_id)
        return _cancelled(action.name)

    if state == STATE_AWAITING_CONFIRMATION:
        if AFFIRM.match(message or ""):
            return _execute(session_id, action, payload)
        if DENY.match(message or ""):
            clear_pending(session_id)
            return _cancelled(action.name)

        if not looks_like_an_answer(message):
            # A question about what they are confirming. Answer it and put the
            # same summary back, rather than refusing to talk until they commit.
            return _defer(session_id, action, payload, message, STATE_AWAITING_CONFIRMATION)

        # Not a yes, not a no, not a question. Most often a correction to the
        # summary just shown -- "actually make it DevFest". Reading it as one is
        # what stops the only route to a small fix being cancel-and-start-again.
        revised, error, options = await _revise(client, action, payload, message)
        if revised:
            return _after_revision(session_id, action, payload, error, options)

        # Nothing usable. Re-ask rather than interpret: executing on an unclear
        # answer would write a row the user never agreed to.
        save_pending(session_id, action.name, payload, STATE_AWAITING_CONFIRMATION)
        return ActionTurn(
            reply=f"Sorry, I need a yes or no. {_confirmation_text(action, payload)}",
            action_name=action.name,
            state=STATE_AWAITING_CONFIRMATION,
            filled=dict(payload["values"]),
            display=dict(payload.get("display", {})),
            options=["Yes", "No"],
        )

    missing = action.missing(payload["values"])

    # Deterministic first. Anything found here needs no model call, and cannot
    # come back empty because a reasoning model spent its token budget thinking.
    candidates: dict[str, str] = {}
    for slot in missing:
        if slot.sniff:
            found = slot.sniff(message)
            if found:
                candidates[slot.name] = found

    still_missing = [slot for slot in missing if slot.name not in candidates]
    if still_missing:
        candidates.update(await _extract(client, message, still_missing, action))

    # We know which slot we last asked about, so if extraction came back empty
    # the reply is almost certainly the answer to that question. Without this the
    # conversation deadlocks: a flaky extraction call re-asks the same question
    # forever and the user has no way forward except cancelling.
    asked = payload.get("asked")
    if not candidates and not fresh and asked and asked not in payload["values"]:
        if looks_like_an_answer(message):
            candidates = {asked: message}
        else:
            # A question, not an answer. Hand it back for the knowledge base to
            # answer and keep the form exactly as it was -- someone who asks
            # "when is that workshop?" halfway through registering should get
            # told, not have the sentence filed as their name.
            return _defer(session_id, action, payload, message, STATE_COLLECTING)

    error, options = _apply(action, payload, candidates)

    if fresh and not error:
        # Pre-fill only after this message has been applied. Contextual
        # validators need their dependencies present: whether a remembered email
        # clashes with an existing registration is unanswerable until the event
        # is known, and pre-filling first would skip that check entirely.
        error, options = _prefill(session_id, action, payload)

    missing = action.missing(payload["values"])

    if error:
        # Count consecutive failures on this slot. A user who cannot phrase what
        # we want needs an exit, not the same question a fourth time.
        attempts = payload.setdefault("attempts", {})
        stuck_on = payload.get("asked") or (missing[0].name if missing else "value")
        attempts[stuck_on] = attempts.get(stuck_on, 0) + 1

        save_pending(session_id, action.name, payload, STATE_COLLECTING)
        reply = error
        if options:
            reply = f"{error} Did you mean: {', '.join(options)}?"
        if attempts[stuck_on] >= 3:
            reply = f"{reply} If this isn't working, say 'cancel' and we'll start over."
        return ActionTurn(
            reply=reply,
            action_name=action.name,
            state=STATE_COLLECTING,
            filled=dict(payload["values"]),
            display=dict(payload.get("display", {})),
            missing=[slot.name for slot in missing],
            asked=payload.get("asked"),
            options=options,
        )

    if missing:
        nxt = missing[0]
        payload["asked"] = nxt.name
        save_pending(session_id, action.name, payload, STATE_COLLECTING)
        return ActionTurn(
            reply=nxt.prompt,
            action_name=action.name,
            state=STATE_COLLECTING,
            filled=dict(payload["values"]),
            display=dict(payload.get("display", {})),
            missing=[slot.name for slot in missing],
            asked=nxt.name,
            options=nxt.option_list(),
        )

    if action.confirm:
        save_pending(session_id, action.name, payload, STATE_AWAITING_CONFIRMATION)
        return ActionTurn(
            reply=_confirmation_text(action, payload),
            action_name=action.name,
            state=STATE_AWAITING_CONFIRMATION,
            filled=dict(payload["values"]),
            display=dict(payload.get("display", {})),
            options=["Yes", "No"],
        )

    return _execute(session_id, action, payload)
