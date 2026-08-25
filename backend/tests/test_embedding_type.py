"""Tests for the portable embedding column.

The SQLite path is what the everyday offline suite exercises; the Postgres
pgvector path is covered separately by the ``pg``-marked retrieval tests.
"""

from __future__ import annotations

import numpy as np
import pytest
from sqlalchemy import select
from sqlalchemy.exc import StatementError

from app.db.models import EMBEDDING_DIM, KBChunk, KBDocument
from app.db.types import DTYPE, Embedding


def _document(session) -> KBDocument:
    document = KBDocument(id="doc", category="test", title="Test", source_label="Test")
    session.add(document)
    session.flush()
    return document


def _chunk(session, chunk_id: str, embedding=None) -> KBChunk:
    chunk = KBChunk(
        id=chunk_id,
        document_id="doc",
        text="A fact.",
        tokens=2,
        entity_refs=[],
        embedding=embedding,
    )
    session.add(chunk)
    return chunk


def test_roundtrip_preserves_values(db_session):
    _document(db_session)
    vector = np.linspace(-1.0, 1.0, EMBEDDING_DIM, dtype=DTYPE)
    _chunk(db_session, "a.one", vector)
    db_session.commit()
    db_session.expunge_all()

    loaded = db_session.get(KBChunk, "a.one")
    assert loaded.embedding.dtype == DTYPE
    assert loaded.embedding.shape == (EMBEDDING_DIM,)
    assert np.allclose(loaded.embedding, vector)


def test_accepts_a_plain_list(db_session):
    """Embedding APIs hand back lists of floats, not numpy arrays."""
    _document(db_session)
    _chunk(db_session, "a.two", [0.5] * EMBEDDING_DIM)
    db_session.commit()
    db_session.expunge_all()

    loaded = db_session.get(KBChunk, "a.two")
    assert np.allclose(loaded.embedding, 0.5)


def test_null_embedding_roundtrips(db_session):
    _document(db_session)
    _chunk(db_session, "a.three", None)
    db_session.commit()
    db_session.expunge_all()

    assert db_session.get(KBChunk, "a.three").embedding is None


def test_wrong_dimension_is_rejected(db_session):
    """A silent dimension mismatch would corrupt every later similarity score,
    so it has to fail at write time rather than at query time."""
    _document(db_session)
    _chunk(db_session, "a.four", np.zeros(EMBEDDING_DIM - 1, dtype=DTYPE))

    # SQLAlchemy wraps bind-parameter errors, so the ValueError arrives inside a
    # StatementError; assert on the message so the guidance stays covered.
    with pytest.raises(StatementError, match="expected 768"):
        db_session.commit()
    db_session.rollback()


def test_returned_array_is_writable(db_session):
    """Callers normalise vectors in place; a read-only buffer view would raise."""
    _document(db_session)
    _chunk(db_session, "a.five", np.ones(EMBEDDING_DIM, dtype=DTYPE))
    db_session.commit()
    db_session.expunge_all()

    loaded = db_session.get(KBChunk, "a.five")
    loaded.embedding /= np.linalg.norm(loaded.embedding)
    assert np.isclose(np.linalg.norm(loaded.embedding), 1.0)


def test_dimension_is_carried_on_the_type():
    assert Embedding(768).dim == 768
    assert db_column_dim() == EMBEDDING_DIM


def db_column_dim() -> int:
    return KBChunk.__table__.c.embedding.type.dim


def test_chunks_are_queryable_without_embeddings(db_session):
    """Seeding leaves embeddings NULL, so ordinary reads must not require them."""
    _document(db_session)
    _chunk(db_session, "a.six", None)
    db_session.commit()

    rows = db_session.scalars(select(KBChunk).where(KBChunk.embedding.is_(None))).all()
    assert [row.id for row in rows] == ["a.six"]
