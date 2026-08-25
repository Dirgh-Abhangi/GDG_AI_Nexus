from __future__ import annotations

import uuid
from collections.abc import Callable, Mapping, Sequence

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.agent.actions.machine import SlotExtraction
from app.agent.schemas import AnswerResult, Intent, UnderstandResult
from app.db.models import ActionLog, Base, Feedback, Registration, UnansweredQuery
from app.db.models import Session as SessionRow
from app.db.session import session_scope
from app.llm.client import StructuredResponse
from app.llm.types import ChatResponse, Usage


@pytest.fixture
def engine():
    """A throwaway in-memory database with foreign keys actually enforced.

    SQLite ignores foreign key constraints unless the pragma is set per
    connection, so without this the schema's FKs would pass tests that the real
    database would reject.
    """
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _fk_pragma(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture
def db_session(engine) -> Session:
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = factory()
    try:
        yield session
    finally:
        session.close()


# ---------------------------------------------------------------------------
# Deterministic stand-in for the LLM
# ---------------------------------------------------------------------------


def _telemetry() -> ChatResponse:
    return ChatResponse(
        content="",
        usage=Usage(prompt_tokens=20, completion_tokens=8),
        model="stub",
        provider="stub",
        entry_id="stub:test:0000",
        latency_ms=7,
    )


class StubLLM:
    """Scripted replacement for ``LLMClient``.

    Every layer above the client takes it by injection, so the whole pipeline --
    routing, slot filling, citation validation, persistence -- runs for real
    while the only non-deterministic component is replaced by a lookup table.

    ``extract`` maps a user message to slot values. Returning ``{}`` for every
    message is the useful worst case: it proves the machine still advances when
    extraction is useless.
    """

    def __init__(
        self,
        *,
        intent: Intent = Intent.FAQ_CLUB,
        extract: Callable[[str], Mapping[str, str]] | None = None,
        answer: AnswerResult | Callable[[str], AnswerResult] | None = None,
        rewrite: Callable[[str], str] | None = None,
    ) -> None:
        self.intent = intent
        self._extract = extract or (lambda _message: {})
        self._answer = answer
        self._rewrite = rewrite
        self.calls: list[str] = []

    async def complete_json(self, messages: Sequence[dict], schema, **_kwargs):
        prompt = messages[-1]["content"]
        self.calls.append(schema.__name__)

        if schema is UnderstandResult:
            message = prompt.split("Latest user message:\n")[-1].split("\n\nReturn")[0]
            return StructuredResponse(
                data=UnderstandResult(
                    intent=self.intent,
                    standalone_query=self._rewrite(message) if self._rewrite else message,
                ),
                response=_telemetry(),
            )

        if schema is SlotExtraction:
            message = prompt.split("User message:\n")[-1].split("\n\nReturn")[0].strip()
            return StructuredResponse(
                data=SlotExtraction(values=dict(self._extract(message))),
                response=_telemetry(),
            )

        # Answer pass. Without a script, echo the top retrieved chunk and cite it,
        # which exercises the grounding gate's success path honestly.
        if callable(self._answer):
            data = self._answer(prompt)
        elif self._answer is not None:
            data = self._answer
        else:
            context = prompt.split("Context:\n")[-1].split("\n\nQuestion:")[0]
            first = context.splitlines()[0] if context.strip() else ""
            if not first:
                data = AnswerResult(answer="", citations=[], self_confidence=0.1, answered=False)
            else:
                chunk_id = first.split("(", 1)[1].split(")", 1)[0]
                data = AnswerResult(
                    answer=first.split(") ", 1)[1],
                    citations=[chunk_id],
                    self_confidence=0.9,
                    answered=True,
                )
        return StructuredResponse(data=data, response=_telemetry())


@pytest.fixture
def stub_llm() -> type[StubLLM]:
    return StubLLM


# ---------------------------------------------------------------------------
# Postgres helpers for pg-marked tests
# ---------------------------------------------------------------------------


@pytest.fixture
def pg_session_id():
    """A real ``sessions`` row, with every trace of it removed afterwards.

    Messages, pending actions and session facts cascade on delete. Registrations,
    feedback, action logs and unanswered queries do **not**: they hold the session
    ID as a plain column so the record survives a purged conversation. That is
    right for production and wrong for tests, where a leftover registration trips
    the unique (event, email) constraint in whichever test runs next.
    """
    session_id = f"pytest-{uuid.uuid4().hex[:12]}"
    with session_scope() as session:
        session.add(SessionRow(id=session_id))

    yield session_id

    with session_scope() as session:
        for model in (Registration, Feedback, ActionLog, UnansweredQuery):
            session.query(model).filter_by(session_id=session_id).delete()
        session.query(SessionRow).filter_by(id=session_id).delete()
