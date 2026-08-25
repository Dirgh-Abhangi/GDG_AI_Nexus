"""Dashboard statistics.

The task brief asks for a dashboard that verifies the system works end to end, so
these endpoints are built around evidence rather than vanity metrics. The two that
matter most:

* ``/unanswered`` -- every refusal, with the reason it was refused. This is the
  knowledge-base gap list, and it is the most useful artifact here: it says what
  the club should write down next.
* ``/pool`` -- credential health, which is the difference between "the assistant
  is broken" and "one key is cooling down".

Refusal rate is reported deliberately. A grounded assistant that never refuses is
not well grounded, it is just confident.
"""

from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import case, func, select

from app.db.models import (
    ActionLog,
    LLMKeyHealth,
    Message,
    PendingAction,
    Registration,
    Session,
    UnansweredQuery,
)
from app.db.session import session_scope

router = APIRouter(prefix="/api/stats", tags=["stats"])


class Overview(BaseModel):
    sessions: int
    messages: int
    user_messages: int
    assistant_messages: int
    refusals: int
    refusal_rate: float
    avg_confidence: float | None
    avg_latency_ms: int | None
    total_tokens: int
    actions_completed: int
    registrations: int
    open_gaps: int


class IntentCount(BaseModel):
    intent: str
    count: int
    refusals: int
    avg_confidence: float | None


class ActionRow(BaseModel):
    id: int
    action_name: str
    status: str
    payload: dict
    result_ref: str | None
    error: str | None
    created_at: dt.datetime


class GapRow(BaseModel):
    id: int
    query: str
    intent: str | None
    reason: str
    top_score: float | None
    resolved: bool
    created_at: dt.datetime


class PoolRow(BaseModel):
    entry_id: str
    provider: str
    account_label: str
    status: str
    success_count: int
    error_count: int
    rate_limit_count: int
    total_tokens: int
    cooldown_until: dt.datetime | None
    last_used_at: dt.datetime | None
    last_error: str | None


class ConfidenceBucket(BaseModel):
    band: str
    count: int


class PendingFormRow(BaseModel):
    session_id: str
    action_name: str
    state: str
    collected: dict[str, str]
    missing: list[str]
    updated_at: dt.datetime


@router.get("/overview", response_model=Overview)
def overview() -> Overview:
    with session_scope() as db:
        assistant = Message.role == "assistant"

        totals = db.execute(
            select(
                func.count(Message.id),
                func.sum(case((Message.role == "user", 1), else_=0)),
                func.sum(case((assistant, 1), else_=0)),
                func.sum(case((Message.refused, 1), else_=0)),
                func.avg(case((assistant, Message.confidence))),
                func.avg(case((assistant, Message.latency_ms))),
                func.sum(func.coalesce(Message.prompt_tokens, 0)),
                func.sum(func.coalesce(Message.completion_tokens, 0)),
            )
        ).one()

        messages, users, assistants, refusals, avg_conf, avg_latency, prompt, completion = totals
        assistants = assistants or 0
        refusals = refusals or 0

        return Overview(
            sessions=db.scalar(select(func.count()).select_from(Session)) or 0,
            messages=messages or 0,
            user_messages=users or 0,
            assistant_messages=assistants,
            refusals=refusals,
            # Share of *answerable attempts* that were withheld, not share of all
            # messages, which would halve the number for no reason.
            refusal_rate=round(refusals / assistants, 4) if assistants else 0.0,
            avg_confidence=round(float(avg_conf), 4) if avg_conf is not None else None,
            avg_latency_ms=int(avg_latency) if avg_latency is not None else None,
            total_tokens=int((prompt or 0) + (completion or 0)),
            actions_completed=db.scalar(
                select(func.count()).select_from(ActionLog).where(ActionLog.status == "completed")
            )
            or 0,
            registrations=db.scalar(select(func.count()).select_from(Registration)) or 0,
            open_gaps=db.scalar(
                select(func.count())
                .select_from(UnansweredQuery)
                .where(UnansweredQuery.resolved.is_(False))
            )
            or 0,
        )


@router.get("/intents", response_model=list[IntentCount])
def intents() -> list[IntentCount]:
    with session_scope() as db:
        rows = db.execute(
            select(
                Message.intent,
                func.count(Message.id),
                func.sum(case((Message.refused, 1), else_=0)),
                func.avg(Message.confidence),
            )
            .where(Message.role == "assistant", Message.intent.is_not(None))
            .group_by(Message.intent)
            .order_by(func.count(Message.id).desc())
        ).all()

    return [
        IntentCount(
            intent=intent,
            count=count,
            refusals=refused or 0,
            avg_confidence=round(float(confidence), 4) if confidence is not None else None,
        )
        for intent, count, refused, confidence in rows
    ]


@router.get("/actions", response_model=list[ActionRow])
def actions(limit: int = Query(50, ge=1, le=200)) -> list[ActionRow]:
    with session_scope() as db:
        rows = db.scalars(select(ActionLog).order_by(ActionLog.id.desc()).limit(limit)).all()
        return [
            ActionRow(
                id=row.id,
                action_name=row.action_name,
                status=row.status,
                # Slot payloads can hold an email, so this endpoint is as
                # sensitive as the registrations table. Phase 2 puts admin auth
                # in front of it.
                payload=dict(row.payload or {}),
                result_ref=row.result_ref,
                error=row.error,
                created_at=row.created_at,
            )
            for row in rows
        ]


@router.get("/unanswered", response_model=list[GapRow])
def unanswered(limit: int = Query(50, ge=1, le=200)) -> list[GapRow]:
    with session_scope() as db:
        rows = db.scalars(
            select(UnansweredQuery).order_by(UnansweredQuery.id.desc()).limit(limit)
        ).all()
        return [
            GapRow(
                id=row.id,
                query=row.query,
                intent=row.intent,
                reason=row.reason,
                top_score=row.top_score,
                resolved=row.resolved,
                created_at=row.created_at,
            )
            for row in rows
        ]


@router.get("/pool", response_model=list[PoolRow])
def pool() -> list[PoolRow]:
    with session_scope() as db:
        rows = db.scalars(select(LLMKeyHealth).order_by(LLMKeyHealth.entry_id)).all()
        return [
            PoolRow(
                entry_id=row.entry_id,
                provider=row.provider,
                account_label=row.account_label,
                status=row.status,
                success_count=row.success_count,
                error_count=row.error_count,
                rate_limit_count=row.rate_limit_count,
                total_tokens=row.prompt_tokens + row.completion_tokens,
                cooldown_until=row.cooldown_until,
                last_used_at=row.last_used_at,
                last_error=row.last_error,
            )
            for row in rows
        ]


@router.get("/confidence", response_model=list[ConfidenceBucket])
def confidence() -> list[ConfidenceBucket]:
    """Distribution across the three bands, plus refusals as their own bucket.

    Refusals are counted separately rather than folded into "low": a refusal is a
    decision not to answer, which is a different thing from a shaky answer.
    """
    with session_scope() as db:
        rows = db.execute(
            select(Message.confidence_band, func.count(Message.id))
            .where(
                Message.role == "assistant",
                Message.refused.is_(False),
                Message.confidence_band.is_not(None),
            )
            .group_by(Message.confidence_band)
        ).all()
        counts = {band: count for band, count in rows}
        refusals = (
            db.scalar(
                select(func.count())
                .select_from(Message)
                .where(Message.role == "assistant", Message.refused.is_(True))
            )
            or 0
        )

    return [
        ConfidenceBucket(band=band, count=counts.get(band, 0)) for band in ("high", "medium", "low")
    ] + [ConfidenceBucket(band="refused", count=refusals)]


@router.get("/forms", response_model=list[PendingFormRow])
def forms() -> list[PendingFormRow]:
    """Forms the assistant is part-way through filling.

    These are live conversations, not history: the actions log records what was
    submitted, and this shows what is still being collected. Seeing a form sit
    half-finished is the clearest signal that a question in the flow is not
    working.
    """
    from app.agent.actions import registry

    with session_scope() as db:
        rows = db.scalars(select(PendingAction).order_by(PendingAction.updated_at.desc())).all()
        pending = []
        for row in rows:
            payload = dict(row.slots or {})
            action = registry.get(row.action_name)
            values = payload.get("values", {})
            pending.append(
                PendingFormRow(
                    session_id=row.session_id,
                    action_name=row.action_name,
                    state=row.state,
                    collected={
                        key: str(value) for key, value in (payload.get("display") or values).items()
                    },
                    missing=[slot.name for slot in action.missing(values)] if action else [],
                    updated_at=row.updated_at,
                )
            )
    return pending
