"""Seed the database from ``club_data``.

Idempotent by design: it upserts on primary key, so running it repeatedly is
safe and it can be used to push knowledge-base edits into an existing database
without losing conversation history.

One subtlety worth stating plainly. When a chunk's text changes, any embedding
already stored for it describes the *old* text. Leaving it in place would mean
retrieval silently ranks against stale vectors -- a bug that produces confidently
wrong citations rather than an error. So a text change clears the embedding, and
M2's embed step recomputes it.
"""

from __future__ import annotations

import argparse
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from app.db.models import Contact, Event, KBChunk, KBDocument, Team
from app.db.session import session_scope
from app.kb import club_data

logger = logging.getLogger(__name__)


class SeedStats:
    """Counts of what the seed run actually changed."""

    def __init__(self) -> None:
        self.created: dict[str, int] = {}
        self.updated: dict[str, int] = {}
        self.embeddings_cleared = 0

    def record(self, kind: str, *, created: bool) -> None:
        bucket = self.created if created else self.updated
        bucket[kind] = bucket.get(kind, 0) + 1

    def total(self, kind: str) -> int:
        return self.created.get(kind, 0) + self.updated.get(kind, 0)

    def summary(self) -> str:
        kinds = sorted(set(self.created) | set(self.updated))
        parts = [
            f"{kind}={self.total(kind)}"
            f" (new {self.created.get(kind, 0)}, updated {self.updated.get(kind, 0)})"
            for kind in kinds
        ]
        if self.embeddings_cleared:
            parts.append(f"embeddings_cleared={self.embeddings_cleared}")
        return ", ".join(parts) if parts else "nothing to do"


def _upsert(session: OrmSession, model: type, pk: str, values: dict, stats: SeedStats) -> object:
    instance = session.get(model, pk)
    created = instance is None
    if created:
        instance = model(id=pk, **values)
        session.add(instance)
    else:
        for field, value in values.items():
            setattr(instance, field, value)
    stats.record(model.__tablename__, created=created)
    return instance


def seed_teams(session: OrmSession, stats: SeedStats) -> None:
    for team in club_data.TEAMS:
        _upsert(
            session,
            Team,
            team.id,
            {
                "name": team.name,
                "lead_name": team.lead_name,
                "description": team.description,
                "email": team.email,
                "sort_order": team.sort_order,
            },
            stats,
        )


def seed_events(session: OrmSession, stats: SeedStats) -> None:
    for event in club_data.EVENTS:
        _upsert(
            session,
            Event,
            event.id,
            {
                "name": event.name,
                "date": event.date,
                "date_text": event.date_text,
                "status": event.status,
                "description": event.description,
                "sort_order": event.sort_order,
            },
            stats,
        )


def seed_contacts(session: OrmSession, stats: SeedStats) -> None:
    for contact in club_data.CONTACTS:
        _upsert(
            session,
            Contact,
            contact.id,
            {
                "role": contact.role,
                "name": contact.name,
                "email": contact.email,
                "sort_order": contact.sort_order,
            },
            stats,
        )


def seed_documents(session: OrmSession, stats: SeedStats) -> None:
    for document in club_data.DOCUMENTS:
        _upsert(
            session,
            KBDocument,
            document.id,
            {
                "category": document.category,
                "title": document.title,
                "source_label": document.source_label,
            },
            stats,
        )


def seed_chunks(session: OrmSession, stats: SeedStats) -> None:
    chunks = club_data.build_chunks()
    incoming_ids = {chunk.id for chunk in chunks}

    for chunk in chunks:
        existing = session.get(KBChunk, chunk.id)
        if existing is None:
            session.add(
                KBChunk(
                    id=chunk.id,
                    document_id=chunk.document_id,
                    text=chunk.text,
                    tokens=chunk.tokens,
                    entity_refs=list(chunk.entity_refs),
                    sort_order=chunk.sort_order,
                )
            )
            stats.record("kb_chunks", created=True)
            continue

        # A changed body invalidates the vector computed from the old body.
        if existing.text != chunk.text and existing.embedding is not None:
            existing.embedding = None
            existing.embedding_model = None
            stats.embeddings_cleared += 1

        existing.document_id = chunk.document_id
        existing.text = chunk.text
        existing.tokens = chunk.tokens
        existing.entity_refs = list(chunk.entity_refs)
        existing.sort_order = chunk.sort_order
        stats.record("kb_chunks", created=False)

    # Chunks removed from club_data must not linger in the corpus, or the bot
    # keeps citing facts that are no longer part of the knowledge base.
    stale = session.scalars(select(KBChunk).where(KBChunk.id.notin_(incoming_ids))).all()
    for chunk in stale:
        session.delete(chunk)
    if stale:
        logger.info("removed %d stale chunk(s): %s", len(stale), [c.id for c in stale])


def seed_all(session: OrmSession) -> SeedStats:
    stats = SeedStats()
    seed_teams(session, stats)
    seed_events(session, stats)
    seed_contacts(session, stats)
    seed_documents(session, stats)
    session.flush()  # documents must exist before chunks reference them
    seed_chunks(session, stats)
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the club knowledge base.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="delete all knowledge-base rows first (conversation data is untouched)",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(message)s")

    with session_scope() as session:
        if args.reset:
            for model in (KBChunk, KBDocument, Team, Event, Contact):
                session.query(model).delete()
            session.flush()
            logger.info("reset: cleared knowledge-base tables")

        stats = seed_all(session)

    logger.info("seed complete: %s", stats.summary())


if __name__ == "__main__":
    main()
