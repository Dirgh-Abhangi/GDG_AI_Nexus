"""Session transcript endpoint.

Lets a refreshed browser tab recover its conversation, and gives the dashboard a
way to read one conversation back with its per-turn telemetry attached.
"""

from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.agent import facts
from app.agent.orchestrator import ensure_session
from app.db.models import Message as MessageRow
from app.db.models import Session as SessionRow
from app.db.session import session_scope

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


class TranscriptMessage(BaseModel):
    id: int
    role: str
    content: str
    intent: str | None = None
    confidence: float | None = None
    confidence_band: str | None = None
    grounding_score: float | None = None
    citations: list[str] = []
    refused: bool = False
    latency_ms: int | None = None
    created_at: dt.datetime


class Transcript(BaseModel):
    session_id: str
    created_at: dt.datetime
    messages: list[TranscriptMessage]


@router.get("/{session_id}", response_model=Transcript)
def transcript(session_id: str) -> Transcript:
    with session_scope() as session:
        record = session.get(SessionRow, session_id)
        if record is None:
            raise HTTPException(status_code=404, detail="No such session.")
        created_at = record.created_at
        rows = session.scalars(
            select(MessageRow).where(MessageRow.session_id == session_id).order_by(MessageRow.id)
        ).all()
        messages = [
            TranscriptMessage(
                id=row.id,
                role=row.role,
                content=row.content,
                intent=row.intent,
                confidence=row.confidence,
                confidence_band=row.confidence_band,
                grounding_score=row.grounding_score,
                citations=list(row.citations or []),
                refused=row.refused,
                latency_ms=row.latency_ms,
                created_at=row.created_at,
            )
            for row in rows
        ]

    return Transcript(session_id=session_id, created_at=created_at, messages=messages)


class StartRequest(BaseModel):
    """Optionally opens the session already knowing who is asking.

    ``facts`` is filtered against ``facts.KNOWN_FACT_KEYS`` on the way in, so a
    client cannot use this to write arbitrary keys; anything unrecognised comes
    back in ``ignored`` rather than being stored or silently dropped.
    """

    session_id: str | None = Field(default=None, max_length=64)
    facts: dict[str, str] = Field(default_factory=dict)


class SessionStart(BaseModel):
    session_id: str
    facts: dict[str, str] = Field(default_factory=dict)
    accepted: list[str] = Field(default_factory=list)
    ignored: list[str] = Field(default_factory=list)


@router.post("", response_model=SessionStart, status_code=201)
def start(request: StartRequest) -> SessionStart:
    """Open a session, seeded with what the client already knows about the user.

    This exists so a signed-in profile can reach the slot machine without the
    user retyping it. The pre-fill path it feeds is the one already used for
    things people mention in passing ("I'm in 2nd year"), so a profile-supplied
    name and a conversationally-supplied one are handled identically from here
    on -- one code path, and no second notion of "what we know about you".

    The facts are stored with source ``volunteered``: the person did state them,
    just on a profile form rather than in the chat. The alternative would be a
    fourth source value and the migration that goes with it, for a distinction
    nothing downstream reads.
    """
    session_id = ensure_session(request.session_id)
    accepted = facts.set_facts(session_id, request.facts, source="volunteered")
    return SessionStart(
        session_id=session_id,
        facts=facts.get_facts(session_id),
        accepted=accepted,
        ignored=sorted(set(request.facts) - set(accepted)),
    )


@router.get("/{session_id}/facts", response_model=dict[str, str])
def known_facts(session_id: str) -> dict[str, str]:
    """What the assistant currently knows about the person asking.

    Lets the form show provenance -- which values it did not have to ask for --
    which is the difference between a form that looks pre-filled and one the
    user can see the reason for.
    """
    return facts.get_facts(session_id)
