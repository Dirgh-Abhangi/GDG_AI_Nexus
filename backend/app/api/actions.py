"""Direct edits to an in-flight form.

The assistant fills these fields conversationally, which is the point, but
conversation is a poor tool for correcting one wrong value: telling it "no, the
email is actually ..." costs a model call and may re-open a slot that was fine.
Editing the field directly is faster and cannot be misheard.

Every edit runs the slot's own validator, so a value typed into the form is held
to exactly the same standard as one the model extracted. The form is a different
door into the same room, not a way around the lock.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.agent.actions import machine, registry
from app.agent.actions.types import STATE_AWAITING_CONFIRMATION, STATE_COLLECTING, SlotError
from app.agent.schemas import ActionField

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/actions", tags=["actions"])


class PendingForm(BaseModel):
    session_id: str
    action_name: str
    action_title: str
    state: str
    fields: list[ActionField] = Field(default_factory=list)
    complete: bool = False


class FieldEdit(BaseModel):
    value: str = Field(min_length=1, max_length=200)


def _load(session_id: str):
    pending = machine.load_pending(session_id)
    if pending is None:
        raise HTTPException(status_code=404, detail="No form is in progress for this session.")
    action_name, payload, state = pending
    action = registry.get(action_name)
    if action is None:
        # A clarification, or an action that no longer exists. Neither is a form.
        raise HTTPException(status_code=404, detail="No editable form for this session.")
    return action, payload, state


def _render(session_id: str, action, payload: dict, state: str) -> PendingForm:
    values, display = payload.get("values", {}), payload.get("display", {})
    asked = payload.get("asked")
    return PendingForm(
        session_id=session_id,
        action_name=action.name,
        action_title=action.title,
        state=state,
        complete=not action.missing(values),
        fields=[
            ActionField(
                name=slot.name,
                label=slot.label or slot.name.replace("_", " ").title(),
                value=display.get(slot.name)
                or (str(values[slot.name]) if slot.name in values else None),
                filled=slot.name in values,
                required=not slot.optional,
                active=asked == slot.name,
                options=slot.option_list(),
            )
            for slot in action.slots
        ],
    )


@router.get("/{session_id}", response_model=PendingForm)
def get_form(session_id: str) -> PendingForm:
    action, payload, state = _load(session_id)
    return _render(session_id, action, payload, state)


@router.patch("/{session_id}/fields/{field_name}", response_model=PendingForm)
def edit_field(session_id: str, field_name: str, edit: FieldEdit) -> PendingForm:
    action, payload, state = _load(session_id)

    slot = action.slot(field_name)
    if slot is None:
        raise HTTPException(status_code=404, detail=f"{action.title} has no field {field_name!r}.")

    values = payload.setdefault("values", {})
    display = payload.setdefault("display", {})

    if slot.validator is not None:
        try:
            # Exclude the field being edited from the context passed to its own
            # validator, so a duplicate check does not see the old value.
            context = {key: value for key, value in values.items() if key != field_name}
            validated = slot.validator(edit.value, context)
        except SlotError as exc:
            detail = str(exc)
            if exc.candidates:
                detail = f"{detail} Did you mean: {', '.join(exc.candidates)}?"
            raise HTTPException(status_code=422, detail=detail) from exc
        values[field_name] = validated.value
        display[field_name] = validated.display
    else:
        values[field_name] = edit.value.strip()
        display[field_name] = edit.value.strip()

    # Editing a field re-opens the form: a value changed after the summary was
    # shown must be confirmed again, or the user could approve one thing and
    # submit another.
    next_state = STATE_COLLECTING if state == STATE_AWAITING_CONFIRMATION else state
    payload["asked"] = None
    machine.save_pending(session_id, action.name, payload, next_state)
    logger.info("form field %s edited directly on session %s", field_name, session_id)

    return _render(session_id, action, payload, next_state)


@router.delete("/{session_id}", status_code=204)
def cancel_form(session_id: str) -> None:
    _load(session_id)
    machine.clear_pending(session_id)
