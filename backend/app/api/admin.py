"""Operational endpoints.

The knowledge base is loaded into memory once at startup, because it changes
when someone reseeds it rather than between requests. The cost of that choice is
that a reseed leaves a running server serving the old corpus, which looks exactly
like the assistant having forgotten something: it refuses questions the database
can now answer, and there is nothing in the reply to say why.

This endpoint closes that gap without a restart.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter
from pydantic import BaseModel

from app.kb import catalog
from app.kb.retriever import get_chunk_store

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/admin", tags=["admin"])


class RefreshResult(BaseModel):
    chunks: int
    aliases: int
    reloaded: bool


@router.post("/refresh", response_model=RefreshResult)
def refresh() -> RefreshResult:
    """Rebuild the lexical index and the entity catalogue from the database.

    Phase 2 puts authentication in front of this along with the rest of the
    admin surface; it is read-only against user data and only rebuilds caches.
    """
    store = get_chunk_store()
    store.refresh()
    catalog.refresh()
    logger.info("knowledge base reloaded: %d chunks", len(store.rows))
    return RefreshResult(chunks=len(store.rows), aliases=store.gazetteer.size, reloaded=True)
