"""Tests for the knowledge-base seed.

These guard the two properties later milestones depend on: the corpus matches
``club_data`` exactly, and re-seeding never corrupts an existing database.
"""

from __future__ import annotations

import re

import numpy as np
from sqlalchemy import func, select

from app.db.models import EMBEDDING_DIM, Contact, Event, KBChunk, KBDocument, Team
from app.kb import club_data
from app.kb.seed import seed_all

CHUNK_ID_PATTERN = re.compile(r"^[a-z][a-z0-9_]*\.[a-z0-9_]+$")


def _fake_vector(fill: float) -> np.ndarray:
    return np.full(EMBEDDING_DIM, fill, dtype=np.float32)


def _count(session, model) -> int:
    return session.scalar(select(func.count()).select_from(model))


# --- source data -----------------------------------------------------------


def test_club_data_self_validates():
    club_data.validate()


def test_source_data_shape():
    assert len(club_data.TEAMS) == 6
    assert len(club_data.EVENTS) == 6
    assert len(club_data.CONTACTS) == 4


def test_chunk_ids_are_unique_and_well_formed():
    chunks = club_data.build_chunks()
    ids = [chunk.id for chunk in chunks]
    assert len(ids) == len(set(ids)), "duplicate chunk IDs"
    for chunk_id in ids:
        assert CHUNK_ID_PATTERN.match(chunk_id), f"malformed chunk ID: {chunk_id}"


def test_chunk_text_is_self_contained():
    """Each chunk is retrieved and cited alone, so it has to stand alone."""
    for chunk in club_data.build_chunks():
        assert chunk.text.strip(), f"{chunk.id} has empty text"
        assert chunk.text.strip().endswith((".", "!", "?")), f"{chunk.id} is not a full sentence"
        assert len(chunk.text.split()) >= 4, f"{chunk.id} is too short to stand alone"


def test_no_fabricated_contact_emails():
    """The source document gives emails for only two of the four contacts."""
    by_id = {contact.id: contact for contact in club_data.CONTACTS}
    assert by_id["president"].email == "president@gdgoncampus.com"
    assert by_id["general"].email == "info@gdgoncampus.com"
    assert by_id["vp"].email is None
    assert by_id["tech_head"].email is None


def test_event_statuses_are_valid():
    statuses = {event.status for event in club_data.EVENTS}
    assert statuses <= {"upcoming", "completed", "cancelled"}
    completed = [event.id for event in club_data.EVENTS if event.status == "completed"]
    assert completed == ["flutter_forward"]


# --- seeding ---------------------------------------------------------------


def test_seed_populates_every_table(db_session):
    stats = seed_all(db_session)
    db_session.commit()

    assert _count(db_session, Team) == 6
    assert _count(db_session, Event) == 6
    assert _count(db_session, Contact) == 4
    assert _count(db_session, KBDocument) == len(club_data.DOCUMENTS)
    assert _count(db_session, KBChunk) == len(club_data.build_chunks())
    assert stats.created["teams"] == 6


def test_seeded_chunks_reference_real_documents(db_session):
    seed_all(db_session)
    db_session.commit()

    document_ids = set(db_session.scalars(select(KBDocument.id)))
    for chunk in db_session.scalars(select(KBChunk)):
        assert chunk.document_id in document_ids


def test_seed_is_idempotent(db_session):
    seed_all(db_session)
    db_session.commit()
    first = {
        "teams": _count(db_session, Team),
        "events": _count(db_session, Event),
        "chunks": _count(db_session, KBChunk),
    }

    stats = seed_all(db_session)
    db_session.commit()

    assert _count(db_session, Team) == first["teams"]
    assert _count(db_session, Event) == first["events"]
    assert _count(db_session, KBChunk) == first["chunks"]
    assert stats.created == {}, "second run should update in place, not insert"


def test_changed_chunk_text_clears_stale_embedding(db_session):
    """A vector computed from replaced text would rank against content that no
    longer exists, producing confident citations to the wrong thing."""
    seed_all(db_session)
    db_session.commit()

    chunk = db_session.scalars(select(KBChunk).order_by(KBChunk.id)).first()
    chunk.embedding = _fake_vector(0.5)
    chunk.embedding_model = "test-model"
    chunk.text = "Deliberately altered text that no longer matches club_data."
    db_session.commit()

    seed_all(db_session)
    db_session.commit()

    db_session.refresh(chunk)
    assert chunk.embedding is None
    assert chunk.embedding_model is None
    assert chunk.text != "Deliberately altered text that no longer matches club_data."


def test_unchanged_chunk_keeps_its_embedding(db_session):
    """Re-seeding must not force a needless re-embed of the whole corpus."""
    seed_all(db_session)
    db_session.commit()

    chunk = db_session.scalars(select(KBChunk).order_by(KBChunk.id)).first()
    chunk.embedding = _fake_vector(0.25)
    chunk.embedding_model = "test-model"
    db_session.commit()

    seed_all(db_session)
    db_session.commit()

    db_session.refresh(chunk)
    assert np.allclose(chunk.embedding, _fake_vector(0.25))
    assert chunk.embedding_model == "test-model"


def test_stale_chunks_are_removed(db_session):
    """A chunk dropped from club_data must leave the corpus, or the bot goes on
    citing a fact the club no longer publishes."""
    seed_all(db_session)
    db_session.commit()

    db_session.add(
        KBChunk(
            id="club.retired_fact",
            document_id=club_data.DOCUMENTS[0].id,
            text="A fact that was removed from the knowledge base.",
            tokens=9,
            entity_refs=[],
        )
    )
    db_session.commit()

    seed_all(db_session)
    db_session.commit()

    assert db_session.get(KBChunk, "club.retired_fact") is None


def test_seed_updates_edited_rows(db_session):
    seed_all(db_session)
    db_session.commit()

    team = db_session.get(Team, "aiml")
    original_lead = team.lead_name
    team.lead_name = "Someone Else"
    db_session.commit()

    seed_all(db_session)
    db_session.commit()

    db_session.refresh(team)
    assert team.lead_name == original_lead
