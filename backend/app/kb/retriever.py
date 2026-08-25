"""Hybrid retrieval: BM25 + pgvector dense search + entity matching.

Three independent signals are fused with Reciprocal Rank Fusion. RRF combines
*rankings* rather than scores, which matters here because a BM25 score, a cosine
similarity and an entity hit-count share no scale -- normalising them against
each other would mean inventing weights with no principled basis.

The component scores are still carried through on every result, because the
refusal gate in M3 needs an absolute "is this query covered at all?" signal, and
a fused RRF score is a poor proxy for that: RRF's top hit scores about the same
whether the match was excellent or merely the least bad.

Degradation is explicit, never silent. If embeddings are unavailable the result
says so in ``degraded_reason`` and BM25 carries the query alone.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Protocol

from sqlalchemy import select, text

from app.config import get_settings
from app.db.session import engine, session_scope
from app.kb.bm25 import BM25Index, normalize_score
from app.kb.entities import Gazetteer
from app.llm.embeddings import Embedder, EmbeddingUnavailable, get_embedder

logger = logging.getLogger(__name__)

#: RRF's damping constant. 60 is the value from the original paper and is what
#: nearly every implementation uses; it keeps any single ranking from dominating.
RRF_K = 60

#: Relative trust in each ranking. Entity matches are precise but sparse, so they
#: nudge rather than decide -- a query naming no entity must not be disadvantaged.
WEIGHT_BM25 = 1.0
WEIGHT_DENSE = 1.0
WEIGHT_ENTITY = 0.5


def reciprocal_rank_fusion(
    rankings: Sequence[Sequence[str]],
    weights: Sequence[float] | None = None,
    k: int = RRF_K,
) -> dict[str, float]:
    """Fuse ranked ID lists into ``{id: score}``. Absent from a list means no
    contribution from it, not a penalty."""
    if weights is None:
        weights = [1.0] * len(rankings)
    scores: dict[str, float] = {}
    for ranking, weight in zip(rankings, weights, strict=False):
        for position, doc_id in enumerate(ranking, start=1):
            scores[doc_id] = scores.get(doc_id, 0.0) + weight / (k + position)
    return scores


@dataclass(slots=True)
class RetrievedChunk:
    id: str
    text: str
    document_id: str
    source_label: str
    bm25_score: float = 0.0
    bm25_norm: float = 0.0
    cosine: float = 0.0
    entity_hits: int = 0
    rrf: float = 0.0
    rank: int = 0

    @property
    def grounding_score(self) -> float:
        """Absolute 0..1 confidence that this chunk actually covers the query.

        The max of the two independent signals rather than a blend: either a
        strong lexical match or a strong semantic one is sufficient evidence, and
        averaging would let a zero from the unavailable leg drag it down.
        """
        return max(self.bm25_norm, self.cosine)


@dataclass(slots=True)
class RetrievalResult:
    query: str
    chunks: list[RetrievedChunk] = field(default_factory=list)
    dense_used: bool = False
    degraded_reason: str | None = None

    @property
    def grounding_score(self) -> float:
        return max((chunk.grounding_score for chunk in self.chunks), default=0.0)

    @property
    def ids(self) -> list[str]:
        return [chunk.id for chunk in self.chunks]

    def by_id(self, chunk_id: str) -> RetrievedChunk | None:
        return next((chunk for chunk in self.chunks if chunk.id == chunk_id), None)


@dataclass(slots=True)
class _ChunkRow:
    id: str
    text: str
    document_id: str
    source_label: str
    entity_refs: tuple[str, ...]


class ChunkStore:
    """Loads the corpus once and holds the BM25 index and gazetteer.

    Rebuilt only on ``refresh()`` -- the knowledge base changes when someone
    reseeds it, not between requests, so paying for an index rebuild per query
    would be pure waste.
    """

    def __init__(self) -> None:
        self._rows: dict[str, _ChunkRow] = {}
        self._index: BM25Index | None = None
        self._gazetteer: Gazetteer | None = None

    def refresh(self) -> None:
        from app.db.models import KBChunk, KBDocument

        with session_scope() as session:
            records = session.execute(
                select(
                    KBChunk.id,
                    KBChunk.text,
                    KBChunk.document_id,
                    KBChunk.entity_refs,
                    KBDocument.source_label,
                ).join(KBDocument, KBChunk.document_id == KBDocument.id)
            ).all()

        self._rows = {
            record.id: _ChunkRow(
                id=record.id,
                text=record.text,
                document_id=record.document_id,
                source_label=record.source_label,
                entity_refs=tuple(record.entity_refs or ()),
            )
            for record in records
        }
        self._index = BM25Index.build([(row.id, row.text) for row in self._rows.values()])
        self._gazetteer = Gazetteer.build(
            [(row.id, row.entity_refs) for row in self._rows.values()]
        )
        logger.info(
            "chunk store loaded: %d chunks, %d aliases",
            len(self._rows),
            self._gazetteer.size,
        )

    def _ensure(self) -> None:
        if self._index is None:
            self.refresh()

    @property
    def index(self) -> BM25Index:
        self._ensure()
        assert self._index is not None
        return self._index

    @property
    def gazetteer(self) -> Gazetteer:
        self._ensure()
        assert self._gazetteer is not None
        return self._gazetteer

    @property
    def rows(self) -> dict[str, _ChunkRow]:
        self._ensure()
        return self._rows

    def build_chunk(self, chunk_id: str) -> RetrievedChunk | None:
        row = self.rows.get(chunk_id)
        if row is None:
            return None
        return RetrievedChunk(
            id=row.id,
            text=row.text,
            document_id=row.document_id,
            source_label=row.source_label,
        )


_store: ChunkStore | None = None


def get_chunk_store() -> ChunkStore:
    global _store
    if _store is None:
        _store = ChunkStore()
    return _store


class Retriever(Protocol):
    async def retrieve(self, query: str, *, top_k: int | None = None) -> RetrievalResult: ...


class BM25Retriever:
    """Lexical-only retrieval. The floor the hybrid degrades to."""

    def __init__(self, store: ChunkStore | None = None) -> None:
        self.store = store or get_chunk_store()

    async def retrieve(self, query: str, *, top_k: int | None = None) -> RetrievalResult:
        top_k = top_k or get_settings().retrieval_top_k
        hits = self.store.index.search(query, top_k=top_k)
        chunks: list[RetrievedChunk] = []
        for position, (chunk_id, score) in enumerate(hits, start=1):
            chunk = self.store.build_chunk(chunk_id)
            if chunk is None:
                continue
            chunk.bm25_score = score
            chunk.bm25_norm = normalize_score(score)
            chunk.rank = position
            chunks.append(chunk)
        return RetrievalResult(
            query=query,
            chunks=chunks,
            dense_used=False,
            degraded_reason="lexical-only retriever",
        )


class HybridRetriever:
    def __init__(
        self,
        store: ChunkStore | None = None,
        embedder: Embedder | None = None,
    ) -> None:
        self.store = store or get_chunk_store()
        self._embedder = embedder
        self._candidate_multiplier = 3

    @property
    def embedder(self) -> Embedder:
        if self._embedder is None:
            self._embedder = get_embedder()
        return self._embedder

    async def retrieve(self, query: str, *, top_k: int | None = None) -> RetrievalResult:
        top_k = top_k or get_settings().retrieval_top_k
        # Each leg proposes more candidates than we finally return, so fusion has
        # room to promote something that only one leg ranked highly.
        candidates = max(top_k * self._candidate_multiplier, top_k)

        lexical = self.store.index.search(query, top_k=candidates)
        bm25_scores = dict(lexical)
        bm25_ranking = [chunk_id for chunk_id, _ in lexical]

        entity_ranking = self.store.gazetteer.rank(query)
        # Computed once and inverted, rather than re-scanning the gazetteer for
        # each candidate.
        alias_matches = self.store.gazetteer.matches(query)
        entity_hits: dict[str, int] = {}
        for chunk_ids in alias_matches.values():
            for chunk_id in chunk_ids:
                entity_hits[chunk_id] = entity_hits.get(chunk_id, 0) + 1

        cosines, degraded_reason = await self._dense(query, candidates)
        dense_ranking = sorted(cosines, key=lambda cid: -cosines[cid])

        fused = reciprocal_rank_fusion(
            [bm25_ranking, dense_ranking, entity_ranking],
            [WEIGHT_BM25, WEIGHT_DENSE, WEIGHT_ENTITY],
        )

        ordered = sorted(fused, key=lambda cid: (-fused[cid], cid))[:top_k]
        chunks: list[RetrievedChunk] = []
        for position, chunk_id in enumerate(ordered, start=1):
            chunk = self.store.build_chunk(chunk_id)
            if chunk is None:
                continue
            raw = bm25_scores.get(chunk_id, 0.0)
            chunk.bm25_score = raw
            chunk.bm25_norm = normalize_score(raw)
            chunk.cosine = cosines.get(chunk_id, 0.0)
            chunk.entity_hits = entity_hits.get(chunk_id, 0)
            chunk.rrf = fused[chunk_id]
            chunk.rank = position
            chunks.append(chunk)

        return RetrievalResult(
            query=query,
            chunks=chunks,
            dense_used=degraded_reason is None,
            degraded_reason=degraded_reason,
        )

    async def _dense(self, query: str, limit: int) -> tuple[dict[str, float], str | None]:
        """Return ``{chunk_id: cosine}`` plus a reason when the leg was skipped."""
        if engine.dialect.name != "postgresql":
            # Dense search is a pgvector SQL query by design. SQLite exists here
            # only to keep the offline unit suite fast, so say so loudly rather
            # than quietly returning lexical results dressed as hybrid.
            return {}, f"dense search requires postgresql, not {engine.dialect.name}"

        try:
            vector = await self.embedder.embed_query(query)
        except EmbeddingUnavailable as exc:
            logger.warning("dense retrieval unavailable, falling back to BM25: %s", exc)
            return {}, f"embeddings unavailable: {exc}"

        literal = "[" + ",".join(f"{value:.7f}" for value in vector.tolist()) + "]"
        try:
            with session_scope() as session:
                rows = session.execute(
                    text(
                        """
                        SELECT id, 1 - (embedding <=> CAST(:vector AS vector)) AS cosine
                        FROM kb_chunks
                        WHERE embedding IS NOT NULL
                        ORDER BY embedding <=> CAST(:vector AS vector)
                        LIMIT :limit
                        """
                    ),
                    {"vector": literal, "limit": limit},
                ).all()
        except Exception as exc:  # pragma: no cover - defensive
            logger.exception("pgvector query failed; falling back to BM25")
            return {}, f"vector search failed: {exc}"

        if not rows:
            return {}, "no chunk embeddings stored yet (run app.kb.embed_chunks)"
        return {row.id: float(row.cosine) for row in rows}, None


def get_retriever() -> Retriever:
    return HybridRetriever()
