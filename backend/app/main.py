"""FastAPI application.

The lexical index and the entity catalogue are built once at startup rather than
per request -- both change when someone reseeds the knowledge base, not between
questions. Building them here also means a corrupt or empty corpus fails loudly
at boot instead of quietly returning nothing to the first user.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import actions, admin, chat, sessions, stats
from app.config import get_settings
from app.kb import catalog
from app.kb.retriever import get_chunk_store
from app.llm.client import get_client

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logging.basicConfig(
        level=logging.DEBUG if settings.debug else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )

    store = get_chunk_store()
    store.refresh()
    catalog.refresh()
    if not store.rows:
        logger.warning(
            "knowledge base is empty -- run 'python -m app.kb.seed' or every "
            "question will be refused for lack of anything to ground on"
        )
    if not settings.enabled_pool_entries():
        logger.warning("LLM_POOL is empty -- /api/chat will return 503 until it is set")

    yield

    await get_client().aclose()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        summary="Grounded FAQ assistant for GDG On Campus.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(chat.router)
    app.include_router(sessions.router)
    app.include_router(stats.router)
    app.include_router(admin.router)
    app.include_router(actions.router)

    @app.get("/api/health", tags=["meta"])
    def health() -> dict:
        """Enough detail to diagnose a broken deployment without shell access.

        ``embedded_chunks`` is the one people will actually need: it is zero
        whenever retrieval is silently running lexical-only, which looks like
        "working, but worse answers" rather than like an outage.
        """
        from sqlalchemy import func, select

        from app.db.models import KBChunk
        from app.db.session import session_scope

        store = get_chunk_store()
        pool = settings.enabled_pool_entries()
        with session_scope() as session:
            embedded = session.scalar(
                select(func.count()).select_from(KBChunk).where(KBChunk.embedding.is_not(None))
            )
        with session_scope() as session:
            stored = session.scalar(select(func.count()).select_from(KBChunk)) or 0

        loaded = len(store.rows)
        return {
            "status": "ok",
            "chunks": loaded,
            # What the database holds, versus what this process loaded at
            # startup. A gap means someone reseeded and the server is serving a
            # stale corpus: POST /api/admin/refresh fixes it without a restart.
            "chunks_in_database": stored,
            "knowledge_base_stale": stored != loaded,
            "embedded_chunks": embedded or 0,
            "dense_retrieval": bool(embedded),
            "pool_entries": len(pool),
            "providers": sorted({entry.provider for entry in pool}),
        }

    return app


app = create_app()
