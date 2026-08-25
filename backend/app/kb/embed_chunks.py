"""Fill ``kb_chunks.embedding``: ``python -m app.kb.embed_chunks``.

Separate from the seed step on purpose. Seeding is offline and free; embedding
costs an API call per chunk, so it should be an explicit act rather than a side
effect of loading data. Seeding already nulls the embedding of any chunk whose
text changed, so the default run here only embeds what actually needs it.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys

from sqlalchemy import select

from app.db.models import KBChunk
from app.db.session import session_scope
from app.llm.embeddings import EmbeddingUnavailable, get_embedder

logger = logging.getLogger(__name__)


async def embed_pending(*, force: bool = False, dry_run: bool = False) -> int:
    embedder = get_embedder()

    with session_scope() as session:
        query = select(KBChunk).order_by(KBChunk.id)
        if not force:
            query = query.where(KBChunk.embedding.is_(None))
        pending = [(chunk.id, chunk.text) for chunk in session.scalars(query)]

    if not pending:
        logger.info("nothing to embed; every chunk already has a current vector")
        return 0

    logger.info("embedding %d chunk(s) with %s", len(pending), embedder.model)
    if dry_run:
        for chunk_id, _ in pending:
            logger.info("  would embed %s", chunk_id)
        return 0

    try:
        vectors = await embedder.embed_documents([text for _, text in pending])
    except EmbeddingUnavailable as exc:
        logger.error("embedding failed: %s", exc)
        logger.error("retrieval still works -- BM25 carries queries alone until this succeeds.")
        return 1
    finally:
        await embedder.aclose()

    with session_scope() as session:
        for (chunk_id, _), vector in zip(pending, vectors, strict=True):
            chunk = session.get(KBChunk, chunk_id)
            if chunk is None:  # pragma: no cover - reseeded mid-run
                continue
            chunk.embedding = vector
            chunk.embedding_model = embedder.model

    logger.info("stored %d embedding(s)", len(vectors))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Embed knowledge-base chunks.")
    parser.add_argument(
        "--force",
        action="store_true",
        help="re-embed every chunk, not just those missing a vector",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="list what would be embedded and stop"
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    return asyncio.run(embed_pending(force=args.force, dry_run=args.dry_run))


if __name__ == "__main__":
    sys.exit(main())
