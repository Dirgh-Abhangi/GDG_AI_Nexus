"""Executors for the three agentic actions.

Kept together rather than in a file each: every one is a short database write
whose interesting logic already lives in its validators. They run only after the
machine has validated every slot and the user has confirmed, so they can trust
their inputs -- with one exception noted below.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.agent.actions.types import ActionOutcome
from app.db.models import Event, Feedback, Registration
from app.db.session import session_scope

logger = logging.getLogger(__name__)


def create_registration(session_id: str, values: Mapping[str, Any]) -> ActionOutcome:
    event_id = str(values["event"])
    email = str(values["email"])

    try:
        with session_scope() as session:
            registration = Registration(
                event_id=event_id,
                full_name=str(values["full_name"]),
                email=email,
                year=values.get("year"),
                team_interest=values.get("team_interest"),
                session_id=session_id,
            )
            session.add(registration)
            session.flush()
            reference = registration.id
            event = session.get(Event, event_id)
            event_name = event.name if event else event_id
            event_date = event.date_text if event else "the scheduled date"
    except IntegrityError:
        # The email validator already checks for a duplicate, but two messages
        # arriving at once can both pass that check. The unique constraint is the
        # real guarantee, so treat the clash as the expected outcome it is.
        logger.info("duplicate registration for %s on %s", email, event_id)
        with session_scope() as session:
            existing = session.scalar(
                select(Registration).where(
                    Registration.event_id == event_id, Registration.email == email
                )
            )
            reference = existing.id if existing else None
        return ActionOutcome(
            reply=(
                f"Looks like {email} was already registered for that event"
                + (f" (reference #{reference})." if reference else ".")
            ),
            result_ref=str(reference) if reference else None,
            status="duplicate",
        )

    return ActionOutcome(
        reply=(
            f"Done. You're registered for {event_name} on {event_date}. "
            f"Your reference is #{reference}, and I've noted {email} as your contact."
        ),
        result_ref=str(reference),
    )


def submit_feedback(session_id: str, values: Mapping[str, Any]) -> ActionOutcome:
    with session_scope() as session:
        feedback = Feedback(
            session_id=session_id,
            subject=str(values["subject"]),
            rating=values.get("rating"),
            comment=str(values["comment"]),
            email=values.get("email"),
        )
        session.add(feedback)
        session.flush()
        reference = feedback.id

    return ActionOutcome(
        reply=(
            f"Thanks, that's logged as feedback #{reference} and it'll reach the core "
            "team. I appreciate you taking the time."
        ),
        result_ref=str(reference),
    )


def check_registration_status(session_id: str, values: Mapping[str, Any]) -> ActionOutcome:
    email = str(values["email"])
    with session_scope() as session:
        rows = session.execute(
            select(Registration.id, Event.name, Event.date_text, Event.status)
            .join(Event, Registration.event_id == Event.id)
            .where(Registration.email == email)
            .order_by(Registration.id)
        ).all()

    if not rows:
        return ActionOutcome(
            reply=(
                f"I don't have any registrations under {email}. If you signed up with "
                "a different address, tell me which one and I'll check again."
            ),
            status="not_found",
        )

    lines = [f"  #{row.id}  {row.name} ({row.date_text}, {row.status})" for row in rows]
    plural = "registration" if len(rows) == 1 else "registrations"
    return ActionOutcome(
        reply=f"Found {len(rows)} {plural} for {email}:\n" + "\n".join(lines),
        result_ref=",".join(str(row.id) for row in rows),
    )
