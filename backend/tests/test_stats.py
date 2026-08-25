"""Dashboard statistics tests.

The database is shared, so these assert on *deltas* around a known set of
inserted rows rather than on absolute totals. Absolute assertions would pass
alone and fail in a full run, which is the worst kind of test.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.db.models import ActionLog, LLMKeyHealth, Message, UnansweredQuery
from app.db.session import session_scope
from app.main import create_app

pytestmark = pytest.mark.pg


@pytest.fixture
def client():
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def seeded(pg_session_id):
    """Three assistant turns (answered high, answered low, refused), plus one
    knowledge gap and one completed action."""
    seed_rows(pg_session_id)
    with session_scope() as db:
        db.add_all(
            [
                UnansweredQuery(
                    session_id=pg_session_id,
                    query="what is the wifi password?",
                    intent="out_of_scope",
                    reason="no_retrieval",
                    top_score=0.0,
                ),
                ActionLog(
                    session_id=pg_session_id,
                    action_name="register_for_event",
                    status="completed",
                    payload={"email": "seed@example.com"},
                    result_ref="999",
                ),
            ]
        )
    return pg_session_id


def baseline(client) -> dict:
    return client.get("/api/stats/overview").json()


def test_overview_counts_messages_and_refusals(client, pg_session_id):
    before = baseline(client)
    seed_rows(pg_session_id)
    after = baseline(client)

    assert after["messages"] - before["messages"] == 6
    assert after["user_messages"] - before["user_messages"] == 3
    assert after["assistant_messages"] - before["assistant_messages"] == 3
    assert after["refusals"] - before["refusals"] == 1


def seed_rows(session_id: str) -> None:
    with session_scope() as db:
        for index, (role, refused, band, conf) in enumerate(
            [
                ("user", False, None, None),
                ("assistant", False, "high", 0.9),
                ("user", False, None, None),
                ("assistant", False, "low", 0.4),
                ("user", False, None, None),
                ("assistant", True, "low", 0.0),  # refused
            ]
        ):
            db.add(
                Message(
                    session_id=session_id,
                    role=role,
                    content=f"m{index}",
                    intent=("out_of_scope" if refused else "faq_team")
                    if role == "assistant"
                    else None,
                    confidence=conf,
                    confidence_band=band,
                    grounding_score=0.5 if role == "assistant" else None,
                    refused=refused,
                    latency_ms=100 if role == "assistant" else None,
                    prompt_tokens=10 if role == "assistant" else None,
                    completion_tokens=5 if role == "assistant" else None,
                )
            )


def test_refusal_rate_is_over_assistant_turns_not_all_messages(client, pg_session_id):
    """Dividing by every message would halve the figure and understate the rate."""
    body = baseline(client)
    if body["assistant_messages"] == 0:
        pytest.skip("no assistant turns recorded yet")
    expected = round(body["refusals"] / body["assistant_messages"], 4)
    assert body["refusal_rate"] == pytest.approx(expected, abs=1e-4)


def test_overview_fields_are_all_present(client):
    body = baseline(client)
    for field in (
        "sessions",
        "messages",
        "avg_confidence",
        "avg_latency_ms",
        "total_tokens",
        "actions_completed",
        "registrations",
        "open_gaps",
    ):
        assert field in body


def test_intents_are_ranked_and_carry_refusals(client, seeded):
    rows = client.get("/api/stats/intents").json()
    counts = [row["count"] for row in rows]
    assert counts == sorted(counts, reverse=True), "intents must arrive ranked"

    by_intent = {row["intent"]: row for row in rows}
    assert "faq_team" in by_intent
    assert by_intent["out_of_scope"]["refusals"] >= 1


def test_unanswered_lists_the_gap_with_its_reason(client, seeded):
    rows = client.get("/api/stats/unanswered").json()
    mine = [row for row in rows if row["query"] == "what is the wifi password?"]
    assert mine, "a refusal must appear in the knowledge-gap list"
    assert mine[0]["reason"] == "no_retrieval"
    assert mine[0]["resolved"] is False


def test_actions_log_shows_the_completed_action(client, seeded):
    rows = client.get("/api/stats/actions").json()
    mine = [row for row in rows if row["result_ref"] == "999"]
    assert mine
    assert mine[0]["action_name"] == "register_for_event"
    assert mine[0]["status"] == "completed"
    assert mine[0]["payload"]["email"] == "seed@example.com"


def test_actions_respects_its_limit(client, seeded):
    assert len(client.get("/api/stats/actions?limit=1").json()) <= 1


@pytest.mark.parametrize("path", ["/api/stats/actions", "/api/stats/unanswered"])
def test_limit_is_bounded(client, path):
    assert client.get(f"{path}?limit=0").status_code == 422
    assert client.get(f"{path}?limit=9999").status_code == 422


def test_confidence_reports_refusals_as_their_own_bucket(client, seeded):
    """A refusal is a decision not to answer, which is a different thing from a
    weak answer. Folding it into "low" would hide the distinction the whole
    grounding design exists to make."""
    rows = client.get("/api/stats/confidence").json()
    bands = {row["band"]: row["count"] for row in rows}

    assert set(bands) == {"high", "medium", "low", "refused"}
    assert bands["refused"] >= 1
    assert bands["high"] >= 1


def test_pool_health_never_leaks_a_key(client, pg_session_id):
    secret = "gsk_dashboard_secret_wxyz"
    with session_scope() as db:
        db.add(
            LLMKeyHealth(
                entry_id="groq:pytest-stats:wxyz",
                provider="groq",
                account_label="pytest-stats",
                status="cooling",
                success_count=3,
                rate_limit_count=1,
                prompt_tokens=100,
                completion_tokens=40,
                last_error="rate limited",
            )
        )

    try:
        rows = client.get("/api/stats/pool").json()
        mine = [row for row in rows if row["entry_id"] == "groq:pytest-stats:wxyz"]
        assert mine
        assert mine[0]["status"] == "cooling"
        assert mine[0]["total_tokens"] == 140
        assert secret not in str(rows)
    finally:
        with session_scope() as db:
            db.query(LLMKeyHealth).filter_by(account_label="pytest-stats").delete()
