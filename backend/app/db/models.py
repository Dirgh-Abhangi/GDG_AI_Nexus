"""SQLAlchemy models.

Two conventions worth knowing before reading further:

1. Knowledge-base rows use **stable, human-readable string primary keys**
   (``team.aiml``, ``event.genai_workshop``). Those IDs are what the model cites,
   what the golden eval asserts on, and what the UI shows the user as provenance,
   so they are part of the contract rather than an implementation detail.

2. Every completed agentic action writes an ``action_log`` row in addition to its
   own domain row. That keeps the dashboard's actions feed uniform, so a future
   action -- a payment, a reminder -- shows up there without any dashboard change.
"""

from __future__ import annotations

import datetime as dt

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.config import get_settings
from app.db.types import Embedding

#: Vector width is fixed at table-creation time, so it comes from settings once
#: rather than being passed around. Changing it requires a migration and a
#: re-embed of the whole corpus.
EMBEDDING_DIM = get_settings().embedding_dimensions


class Base(DeclarativeBase):
    pass


def _now_column() -> Mapped[dt.datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


# ---------------------------------------------------------------------------
# Club knowledge base (structured source of truth)
# ---------------------------------------------------------------------------


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    lead_name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    #: Nullable because the source document supplies no team addresses. What is
    #: seeded today is placeholder data on a .example domain, replaceable from
    #: the admin panel without touching code.
    email: Mapped[str | None] = mapped_column(String(160))
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint("status IN ('upcoming', 'completed', 'cancelled')", name="ck_event_status"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    date: Mapped[dt.date | None] = mapped_column()
    date_text: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    registrations: Mapped[list[Registration]] = relationship(back_populates="event")


class Contact(Base):
    __tablename__ = "contacts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    role: Mapped[str] = mapped_column(String(96), nullable=False)
    name: Mapped[str | None] = mapped_column(String(128))
    email: Mapped[str | None] = mapped_column(String(160))
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


# ---------------------------------------------------------------------------
# Retrieval corpus (derived from the structured rows above by kb/seed.py)
# ---------------------------------------------------------------------------


class KBDocument(Base):
    __tablename__ = "kb_documents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    source_label: Mapped[str] = mapped_column(String(160), nullable=False)

    chunks: Mapped[list[KBChunk]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


class KBChunk(Base):
    __tablename__ = "kb_chunks"

    #: Stable human-readable ID, e.g. ``team.aiml``. Cited verbatim by the model.
    id: Mapped[str] = mapped_column(String(96), primary_key=True)
    document_id: Mapped[str] = mapped_column(
        ForeignKey("kb_documents.id", ondelete="CASCADE"), nullable=False
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    #: Entity names this chunk is about, driving the retriever's entity boost.
    entity_refs: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    #: pgvector column on Postgres, float32 bytes on SQLite. NULL until M2's
    #: embed step runs, and reset to NULL whenever ``text`` changes.
    embedding: Mapped[object | None] = mapped_column(Embedding(EMBEDDING_DIM))
    embedding_model: Mapped[str | None] = mapped_column(String(96))
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    document: Mapped[KBDocument] = relationship(back_populates="chunks")


class QueryEmbeddingCache(Base):
    """Query-side embeddings are cached so repeated questions cost no API call."""

    __tablename__ = "query_embedding_cache"

    query_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    query_text: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str] = mapped_column(String(96), nullable=False)
    embedding: Mapped[object] = mapped_column(Embedding(EMBEDDING_DIM), nullable=False)
    created_at: Mapped[dt.datetime] = _now_column()


# ---------------------------------------------------------------------------
# Conversation
# ---------------------------------------------------------------------------


class Session(Base):
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_label: Mapped[str | None] = mapped_column(String(128))
    created_at: Mapped[dt.datetime] = _now_column()
    last_active_at: Mapped[dt.datetime] = _now_column()

    messages: Mapped[list[Message]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant')", name="ck_message_role"),
        Index("ix_messages_session_created", "session_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)

    # Assistant-turn telemetry. All NULL on user turns.
    intent: Mapped[str | None] = mapped_column(String(48), index=True)
    standalone_query: Mapped[str | None] = mapped_column(Text)
    confidence: Mapped[float | None] = mapped_column(Float)
    confidence_band: Mapped[str | None] = mapped_column(String(16))
    grounding_score: Mapped[float | None] = mapped_column(Float)
    citations: Mapped[list[str] | None] = mapped_column(JSON)
    refused: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer)
    completion_tokens: Mapped[int | None] = mapped_column(Integer)
    provider: Mapped[str | None] = mapped_column(String(32))
    pool_entry_id: Mapped[str | None] = mapped_column(String(128))
    created_at: Mapped[dt.datetime] = _now_column()

    session: Mapped[Session] = relationship(back_populates="messages")


class PendingAction(Base):
    """In-flight slot filling for one session.

    Slot state lives here rather than in the model's context window, which is
    precisely where conversational form-filling normally falls apart.
    """

    __tablename__ = "pending_actions"
    __table_args__ = (
        UniqueConstraint("session_id", name="uq_pending_action_session"),
        CheckConstraint(
            "state IN ('collecting', 'awaiting_confirmation', 'completed', 'cancelled')",
            name="ck_pending_action_state",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False
    )
    action_name: Mapped[str] = mapped_column(String(64), nullable=False)
    slots: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    state: Mapped[str] = mapped_column(String(32), default="collecting", nullable=False)
    created_at: Mapped[dt.datetime] = _now_column()
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class SessionFact(Base):
    """A fact the user volunteered about themselves during this session.

    Two jobs at once: personalising answers ("yes, you're eligible") and
    pre-filling agentic-action slots, so a later event registration never
    re-asks what the user already said earlier in the conversation. Scoped to
    a session (not a person) because there is no durable user identity here --
    the session *is* the identity, and it ends when the conversation does.
    """

    __tablename__ = "session_facts"
    __table_args__ = (
        # One current value per fact per session -- a correction overwrites
        # rather than accumulating a history of guesses.
        UniqueConstraint("session_id", "key", name="uq_session_fact_key"),
        CheckConstraint(
            "source IN ('volunteered', 'collected', 'inferred')", name="ck_session_fact_source"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False
    )
    key: Mapped[str] = mapped_column(String(64), nullable=False)
    value: Mapped[str] = mapped_column(String(500), nullable=False)
    source: Mapped[str] = mapped_column(String(24), nullable=False)
    created_at: Mapped[dt.datetime] = _now_column()
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


# ---------------------------------------------------------------------------
# Agentic action results
# ---------------------------------------------------------------------------


class ActionLog(Base):
    """Uniform audit trail for every completed or failed action."""

    __tablename__ = "action_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str | None] = mapped_column(ForeignKey("sessions.id", ondelete="SET NULL"))
    action_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    result_ref: Mapped[str | None] = mapped_column(String(96))
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = _now_column()


class Registration(Base):
    __tablename__ = "registrations"
    __table_args__ = (
        # One person, one seat. The action layer turns the resulting conflict
        # into a friendly "you're already registered" instead of a 500.
        UniqueConstraint("event_id", "email", name="uq_registration_event_email"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(ForeignKey("events.id"), nullable=False)
    full_name: Mapped[str] = mapped_column(String(128), nullable=False)
    email: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    year: Mapped[int | None] = mapped_column(Integer)
    team_interest: Mapped[str | None] = mapped_column(String(64))
    session_id: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[dt.datetime] = _now_column()

    event: Mapped[Event] = relationship(back_populates="registrations")


class Feedback(Base):
    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str | None] = mapped_column(String(64))
    subject: Mapped[str] = mapped_column(String(160), nullable=False)
    rating: Mapped[int | None] = mapped_column(Integer)
    comment: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str | None] = mapped_column(String(160))
    created_at: Mapped[dt.datetime] = _now_column()


# ---------------------------------------------------------------------------
# Observability
# ---------------------------------------------------------------------------


class UnansweredQuery(Base):
    """Every refusal lands here -- the knowledge-base gap list."""

    __tablename__ = "unanswered_queries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str | None] = mapped_column(String(64))
    query: Mapped[str] = mapped_column(Text, nullable=False)
    standalone_query: Mapped[str | None] = mapped_column(Text)
    intent: Mapped[str | None] = mapped_column(String(48))
    reason: Mapped[str] = mapped_column(String(48), nullable=False)
    top_score: Mapped[float | None] = mapped_column(Float)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[dt.datetime] = _now_column()


class LLMKeyHealth(Base):
    """Pool health, mirrored to the DB so it survives serverless cold starts."""

    __tablename__ = "llm_key_health"
    __table_args__ = (
        CheckConstraint("status IN ('healthy', 'cooling', 'dead')", name="ck_key_health_status"),
    )

    entry_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    account_label: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="healthy", nullable=False)
    cooldown_until: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    last_used_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    success_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rate_limit_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text)
