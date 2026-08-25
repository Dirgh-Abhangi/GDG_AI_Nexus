"""HTTP layer tests.

The LLM is swapped through ``dependency_overrides`` rather than by patching, so
routing, the grounding gate and persistence all run for real against Postgres and
only the model is scripted.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.agent.schemas import AnswerResult, Intent
from app.api import deps
from app.db.models import Session as SessionRow
from app.db.session import session_scope
from app.llm.types import AllProvidersExhausted, EmptyPoolError
from app.main import create_app

pytestmark = pytest.mark.pg


@pytest.fixture
def client(stub_llm):
    app = create_app()
    app.dependency_overrides[deps.llm_client] = lambda: stub_llm(intent=Intent.FAQ_TEAM)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def failing_client():
    """Builds a client whose model raises the given infrastructure error."""

    def build(error: Exception):
        class Broken:
            async def complete_json(self, *_args, **_kwargs):
                raise error

        app = create_app()
        app.dependency_overrides[deps.llm_client] = lambda: Broken()
        return TestClient(app)

    return build


def _cleanup(session_id: str) -> None:
    with session_scope() as session:
        session.query(SessionRow).filter_by(id=session_id).delete()


# --- health ---------------------------------------------------------------


def test_health_reports_corpus_and_pool_state(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["chunks"] > 0
    # dense_retrieval must reflect reality rather than optimism: it is what tells
    # an operator that answers are running lexical-only.
    assert body["dense_retrieval"] == (body["embedded_chunks"] > 0)


# --- chat -----------------------------------------------------------------


def test_chat_returns_a_grounded_turn(client):
    response = client.post("/api/chat", json={"message": "Who leads the AIML team?"})
    assert response.status_code == 200

    body = response.json()
    assert body["answer"]
    assert body["intent"] == "faq_team"
    assert body["citations"], "a grounded answer must arrive with its sources"
    assert body["confidence_band"] in {"high", "medium", "low"}
    assert body["refused"] is False
    assert body["latency_ms"] >= 0
    _cleanup(body["session_id"])


def test_chat_continues_an_existing_session(client):
    first = client.post("/api/chat", json={"message": "Who leads the AIML team?"}).json()
    second = client.post(
        "/api/chat",
        json={"message": "Who leads the Cloud team?", "session_id": first["session_id"]},
    ).json()

    assert second["session_id"] == first["session_id"]
    transcript = client.get(f"/api/sessions/{first['session_id']}").json()
    assert len(transcript["messages"]) == 4
    _cleanup(first["session_id"])


def test_chat_creates_a_session_for_an_unknown_id(client):
    """A stale client ID should keep working rather than losing the conversation."""
    response = client.post(
        "/api/chat", json={"message": "Who leads AIML?", "session_id": "not-seen-before"}
    )
    assert response.status_code == 200
    assert response.json()["session_id"] == "not-seen-before"
    _cleanup("not-seen-before")


@pytest.mark.parametrize(
    "payload",
    [
        {"message": "   "},
        {"message": ""},
        {},
        {"message": "x" * 2001},
    ],
)
def test_chat_rejects_malformed_input(client, payload):
    assert client.post("/api/chat", json=payload).status_code == 422


def test_missing_credentials_returns_503_not_a_polite_lie(failing_client):
    """A configuration problem must not be reported as a knowledge-base gap.

    Answering "I don't have that in the club information" here would blame the
    corpus for an unset environment variable, and would file a phantom row in the
    gap list that the dashboard then shows as real.
    """
    with failing_client(EmptyPoolError("no credentials")) as broken:
        response = broken.post("/api/chat", json={"message": "Who leads AIML?"})
    assert response.status_code == 503
    assert "LLM_POOL" in response.json()["detail"]


def test_exhausted_pool_returns_503_with_a_retry_hint(failing_client):
    with failing_client(AllProvidersExhausted("all cooling")) as broken:
        response = broken.post("/api/chat", json={"message": "Who leads AIML?"})
    assert response.status_code == 503
    assert "try again" in response.json()["detail"].lower()


def test_refused_answer_still_returns_200_with_the_reason(stub_llm):
    """A refusal is a valid answer, not an error: the client renders it."""
    app = create_app()
    app.dependency_overrides[deps.llm_client] = lambda: stub_llm(
        intent=Intent.FAQ_CLUB,
        answer=AnswerResult(answer="", citations=[], self_confidence=0.1, answered=False),
    )
    with TestClient(app) as test_client:
        body = test_client.post("/api/chat", json={"message": "Who leads AIML?"}).json()

    assert body["refused"] is True
    assert body["refusal_reason"] in {"model_declined", "no_retrieval"}
    assert body["citations"] == []
    _cleanup(body["session_id"])


def test_fabricated_citations_are_dropped_before_reaching_the_client(stub_llm):
    """The gate runs server-side, so invented chunk IDs never render as sources."""
    app = create_app()
    app.dependency_overrides[deps.llm_client] = lambda: stub_llm(
        intent=Intent.FAQ_TEAM,
        answer=AnswerResult(
            answer="It is led by someone invented.",
            citations=["team.ghost", "team.fake"],
            self_confidence=0.99,
            answered=True,
        ),
    )
    with TestClient(app) as test_client:
        body = test_client.post("/api/chat", json={"message": "Who leads AIML?"}).json()

    assert body["refused"] is True
    assert body["refusal_reason"] == "no_valid_citations"
    assert body["citations"] == []
    assert set(body["invalid_citations"]) == {"team.ghost", "team.fake"}
    _cleanup(body["session_id"])


# --- sessions -------------------------------------------------------------


def test_transcript_carries_per_turn_telemetry(client):
    body = client.post("/api/chat", json={"message": "Who leads the AIML team?"}).json()
    transcript = client.get(f"/api/sessions/{body['session_id']}").json()

    assistant = [m for m in transcript["messages"] if m["role"] == "assistant"][0]
    assert assistant["intent"] == "faq_team"
    assert assistant["confidence"] is not None
    assert assistant["citations"]
    _cleanup(body["session_id"])


def test_unknown_session_is_404(client):
    assert client.get("/api/sessions/does-not-exist").status_code == 404


# --- opening a session with a known user -----------------------------------
#
# The point of this endpoint is that a signed-in profile reaches the slot
# machine without the user retyping it. What it must not become is a way for a
# client to write arbitrary keys into the fact store, so both halves are pinned.


def test_start_session_seeds_facts(client):
    response = client.post(
        "/api/sessions",
        json={"facts": {"full_name": "Alex Sharma", "email": "alex@campus.edu"}},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["session_id"]
    assert body["facts"]["full_name"] == "Alex Sharma"
    assert sorted(body["accepted"]) == ["email", "full_name"]


def test_start_session_normalises_the_year(client):
    """ "3rd year" and "3" are the same fact. Storing both spellings would make
    a slot pre-filled from a profile differ from one filled in conversation."""
    body = client.post("/api/sessions", json={"facts": {"year": "3rd year"}}).json()
    assert body["facts"]["year"] == "3"


def test_start_session_refuses_unknown_keys(client):
    """A client cannot widen the user profile by sending extra keys. Rejected
    ones come back named, rather than being silently dropped."""
    body = client.post(
        "/api/sessions",
        json={"facts": {"full_name": "Alex Sharma", "nickname": "Al", "gpa": "9.1"}},
    ).json()
    assert body["accepted"] == ["full_name"]
    assert body["ignored"] == ["gpa", "nickname"]
    assert "nickname" not in body["facts"]


def test_start_session_adopts_an_existing_id(client):
    first = client.post("/api/sessions", json={"facts": {"year": "2"}}).json()
    second = client.post(
        "/api/sessions",
        json={"session_id": first["session_id"], "facts": {"full_name": "Alex Sharma"}},
    ).json()
    assert second["session_id"] == first["session_id"]
    # The second call adds to what the first stored rather than replacing it.
    assert second["facts"] == {"year": "2", "full_name": "Alex Sharma"}


def test_known_facts_endpoint_reads_them_back(client):
    session_id = client.post("/api/sessions", json={"facts": {"email": "alex@campus.edu"}}).json()[
        "session_id"
    ]
    response = client.get(f"/api/sessions/{session_id}/facts")
    assert response.status_code == 200
    assert response.json() == {"email": "alex@campus.edu"}


def test_known_facts_is_empty_for_an_unknown_session(client):
    """Facts are a convenience layer, so an unknown session reads as "nothing
    known yet" rather than 404 -- the caller has nothing useful to do with an
    error here."""
    assert client.get("/api/sessions/nope/facts").json() == {}
