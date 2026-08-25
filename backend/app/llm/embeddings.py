"""Embedding provider layer for retrieval.

Two providers are supported -- Gemini as the primary, Jina as a backup -- behind
one ``Embedder`` interface, plus a ``NullEmbedder`` that makes "no key
configured" a first-class, non-fatal state rather than an import-time crash.
Retrieval degrades to BM25-only whenever embeddings are unavailable, and that
only works if every failure mode collapses to the single ``EmbeddingUnavailable``
exception below -- callers check for exactly that type, not for httpx internals.

Two provider-specific correctness traps are worth calling out up front, because
neither one raises an error when gotten wrong -- they just quietly make
retrieval worse:

* **Task-type asymmetry.** Gemini's embedding space is trained so a document
  embedded for storage and a query embedded for search are not the same
  operation, even for identical text -- see ``GeminiEmbedder._embed``.
* **Manual normalization.** Requesting a non-native output dimensionality from
  ``gemini-embedding-001`` returns vectors that are not unit-length; cosine
  similarity against them is silently wrong unless every vector is L2-normalized
  before it is stored or compared. Applied uniformly to both providers here so
  storage never has to know which provider produced a given row.

Query embeddings are cached (``CachingEmbedder``); document embeddings are not,
since seeding embeds each chunk exactly once and caching it would only add rows.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from collections.abc import Sequence
from typing import Protocol

import httpx
import numpy as np
from sqlalchemy.exc import IntegrityError

from app.config import get_settings
from app.db.models import QueryEmbeddingCache
from app.db.session import session_scope

logger = logging.getLogger(__name__)

GEMINI_EMBED_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:embedContent"
JINA_EMBED_URL = "https://api.jina.ai/v1/embeddings"


class EmbeddingUnavailable(RuntimeError):
    """The embedding provider is down, unconfigured, or out of quota.

    Deliberately one exception type covering every failure mode (auth, rate
    limit, timeout, malformed response) so callers can catch it once and fall
    back to BM25-only retrieval instead of pattern-matching on httpx errors.
    """


class Embedder(Protocol):
    model: str
    dimensions: int

    async def embed_documents(self, texts: Sequence[str]) -> list[np.ndarray]: ...

    async def embed_query(self, text: str) -> np.ndarray: ...

    async def aclose(self) -> None: ...


def _normalize(vector: np.ndarray) -> np.ndarray:
    """L2-normalize to unit length.

    Google's docs state that ``gemini-embedding-001`` returns raw, non-unit
    vectors at any output dimensionality other than its native 3072 -- and we
    request 768, so this always applies. Applying it to Jina's output too keeps
    every stored vector on the same footing regardless of which provider made
    it. A zero vector (degenerate input, or a provider glitch) is returned
    as-is rather than dividing by zero.
    """
    vector = vector.astype(np.float32, copy=False)
    norm = float(np.linalg.norm(vector))
    if norm == 0.0:
        return vector
    return (vector / norm).astype(np.float32)


def _http_error_message(response: httpx.Response) -> str:
    try:
        body = response.json()
        return body.get("error", {}).get("message") or response.text[:300]
    except ValueError:
        return response.text[:300]


class GeminiEmbedder:
    """Embeds via Gemini's ``embedContent`` endpoint."""

    def __init__(
        self,
        api_key: str,
        *,
        model: str = "gemini-embedding-001",
        dimensions: int = 768,
        http_client: httpx.AsyncClient | None = None,
        timeout: float = 30.0,
        concurrency: int = 5,
    ) -> None:
        self._api_key = api_key
        self.model = model
        self.dimensions = dimensions
        self._timeout = timeout
        self._client = http_client
        self._owns_client = http_client is None
        # Seeding fans out ~32 chunks at once. One-at-a-time is slow, unbounded
        # is an invitation to a 429; five concurrent requests is a middle ground.
        self._semaphore = asyncio.Semaphore(concurrency)

    async def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self._timeout)
        return self._client

    async def aclose(self) -> None:
        if self._client is not None and self._owns_client:
            await self._client.aclose()
            self._client = None

    async def embed_documents(self, texts: Sequence[str]) -> list[np.ndarray]:
        async def _one(text: str) -> np.ndarray:
            async with self._semaphore:
                return await self._embed(text, task_type="RETRIEVAL_DOCUMENT")

        # asyncio.gather preserves input order in its results regardless of
        # completion order, which is what callers rely on to zip vectors back
        # onto the chunks they came from.
        return list(await asyncio.gather(*(_one(text) for text in texts)))

    async def embed_query(self, text: str) -> np.ndarray:
        # RETRIEVAL_QUERY, never RETRIEVAL_DOCUMENT: using the document task
        # type for queries (or vice versa) does not error -- it just measurably
        # degrades retrieval, because the two task types embed into related but
        # distinct subspaces.
        return await self._embed(text, task_type="RETRIEVAL_QUERY")

    async def _embed(self, text: str, *, task_type: str) -> np.ndarray:
        url = GEMINI_EMBED_URL.format(model=self.model)
        payload = {
            "content": {"parts": [{"text": text}]},
            "taskType": task_type,
            "outputDimensionality": self.dimensions,
        }
        client = await self._http()
        try:
            response = await client.post(
                url,
                json=payload,
                headers={"x-goog-api-key": self._api_key, "Content-Type": "application/json"},
                timeout=self._timeout,
            )
        except httpx.TimeoutException as exc:
            raise EmbeddingUnavailable(
                f"Gemini embedding request timed out after {self._timeout}s"
            ) from exc
        except httpx.HTTPError as exc:
            raise EmbeddingUnavailable(f"Gemini embedding request failed: {exc}") from exc

        if response.status_code >= 400:
            raise self._classify(response)

        try:
            body = response.json()
            values = body["embedding"]["values"]
        except (ValueError, KeyError) as exc:
            raise EmbeddingUnavailable(f"unreadable Gemini embedding response: {exc}") from exc

        return _normalize(np.asarray(values, dtype=np.float32))

    @staticmethod
    def _classify(response: httpx.Response) -> EmbeddingUnavailable:
        status = response.status_code
        message = _http_error_message(response)
        if status in (401, 403):
            return EmbeddingUnavailable(
                f"Gemini rejected the request ({status}): {message} -- check GEMINI_API_KEY"
            )
        if status == 429:
            return EmbeddingUnavailable(f"Gemini embedding quota exhausted: {message}")
        return EmbeddingUnavailable(f"Gemini embedding failed ({status}): {message}")


class JinaEmbedder:
    """Backup provider. OpenAI-shaped request/response over ``/v1/embeddings``."""

    def __init__(
        self,
        api_key: str,
        *,
        model: str = "jina-embeddings-v3",
        dimensions: int = 768,
        http_client: httpx.AsyncClient | None = None,
        timeout: float = 30.0,
    ) -> None:
        self._api_key = api_key
        self.model = model
        self.dimensions = dimensions
        self._timeout = timeout
        self._client = http_client
        self._owns_client = http_client is None

    async def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self._timeout)
        return self._client

    async def aclose(self) -> None:
        if self._client is not None and self._owns_client:
            await self._client.aclose()
            self._client = None

    async def embed_documents(self, texts: Sequence[str]) -> list[np.ndarray]:
        return await self._embed(list(texts), task="retrieval.passage")

    async def embed_query(self, text: str) -> np.ndarray:
        vectors = await self._embed([text], task="retrieval.query")
        return vectors[0]

    async def _embed(self, texts: list[str], *, task: str) -> list[np.ndarray]:
        payload = {
            "model": self.model,
            "task": task,
            "dimensions": self.dimensions,
            "input": texts,
        }
        client = await self._http()
        try:
            response = await client.post(
                JINA_EMBED_URL,
                json=payload,
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                },
                timeout=self._timeout,
            )
        except httpx.TimeoutException as exc:
            raise EmbeddingUnavailable(
                f"Jina embedding request timed out after {self._timeout}s"
            ) from exc
        except httpx.HTTPError as exc:
            raise EmbeddingUnavailable(f"Jina embedding request failed: {exc}") from exc

        if response.status_code >= 400:
            raise self._classify(response)

        try:
            data = response.json()["data"]
            # The API is not documented to preserve request order, especially
            # under batching -- sort by the index it hands back rather than
            # trust list position, or vectors silently pair with the wrong text.
            ordered = sorted(data, key=lambda item: item["index"])
            return [_normalize(np.asarray(item["embedding"], dtype=np.float32)) for item in ordered]
        except (ValueError, KeyError, TypeError) as exc:
            raise EmbeddingUnavailable(f"unreadable Jina embedding response: {exc}") from exc

    @staticmethod
    def _classify(response: httpx.Response) -> EmbeddingUnavailable:
        status = response.status_code
        message = _http_error_message(response)
        if status in (401, 403):
            return EmbeddingUnavailable(
                f"Jina rejected the request ({status}): {message} -- check JINA_API_KEY"
            )
        if status == 429:
            return EmbeddingUnavailable(f"Jina embedding quota exhausted: {message}")
        return EmbeddingUnavailable(f"Jina embedding failed ({status}): {message}")


class NullEmbedder:
    """Returned when no embedding provider is configured.

    Every method raises, so the assistant runs BM25-only out of the box
    instead of crashing at import time or worse -- silently returning zero
    vectors that would poison cosine similarity everywhere they're compared.
    """

    def __init__(self, *, dimensions: int, model: str = "none") -> None:
        self.model = model
        self.dimensions = dimensions

    async def embed_documents(self, texts: Sequence[str]) -> list[np.ndarray]:
        raise EmbeddingUnavailable(
            "No embedding provider configured -- set GEMINI_API_KEY or JINA_API_KEY"
        )

    async def embed_query(self, text: str) -> np.ndarray:
        raise EmbeddingUnavailable(
            "No embedding provider configured -- set GEMINI_API_KEY or JINA_API_KEY"
        )

    async def aclose(self) -> None:
        return None


class CachingEmbedder:
    """Decorator caching query embeddings only.

    Documents are embedded once at seed time, so caching them would add a row
    per chunk for no reuse. Queries repeat across sessions and users, so those
    are worth a lookup.
    """

    def __init__(self, wrapped: Embedder) -> None:
        self._wrapped = wrapped

    @property
    def model(self) -> str:
        return self._wrapped.model

    @property
    def dimensions(self) -> int:
        return self._wrapped.dimensions

    async def embed_documents(self, texts: Sequence[str]) -> list[np.ndarray]:
        return await self._wrapped.embed_documents(texts)

    async def embed_query(self, text: str) -> np.ndarray:
        key = self._cache_key(text)

        cached = self._read_cache(key)
        if cached is not None:
            return cached

        vector = await self._wrapped.embed_query(text)
        self._write_cache(key, text, vector)
        return vector

    async def aclose(self) -> None:
        await self._wrapped.aclose()

    def _cache_key(self, text: str) -> str:
        # Lowercased and whitespace-collapsed so "Free Food?" and "free  food"
        # share a row. Model and dimensions are folded into the hash so
        # switching either one starts a fresh cache instead of silently
        # serving vectors from a model that no longer matches the corpus.
        normalized = re.sub(r"\s+", " ", text.strip().lower())
        raw = f"{self.model}:{self.dimensions}:{normalized}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _read_cache(self, key: str) -> np.ndarray | None:
        try:
            with session_scope() as db:
                row = db.get(QueryEmbeddingCache, key)
                if row is None:
                    return None
                return np.asarray(row.embedding, dtype=np.float32)
        except Exception:
            # A broken cache should slow the assistant down (one extra API
            # call), not take it offline.
            logger.exception("query embedding cache read failed for key %s", key)
            return None

    def _write_cache(self, key: str, text: str, vector: np.ndarray) -> None:
        try:
            with session_scope() as db:
                db.add(
                    QueryEmbeddingCache(
                        query_hash=key,
                        query_text=text,
                        model=self.model,
                        embedding=vector,
                    )
                )
        except IntegrityError:
            # Two concurrent misses raced on the same hash. Whichever loses
            # the insert still has a usable vector in hand, so this is a
            # success from the caller's point of view, not a failure.
            pass
        except Exception:
            logger.exception("query embedding cache write failed for key %s", key)


def get_embedder() -> Embedder:
    """Build the embedder from settings.

    Gemini first, Jina as backup, ``NullEmbedder`` -- and BM25-only retrieval
    -- if neither key is set. Logged at INFO because a silent fallback here is
    exactly the kind of degradation that needs to show up in the logs, not get
    discovered when someone notices retrieval quality dropped.
    """
    settings = get_settings()

    if settings.gemini_api_key:
        logger.info(
            "embeddings: using Gemini (%s, %dd)",
            settings.embedding_model,
            settings.embedding_dimensions,
        )
        return CachingEmbedder(
            GeminiEmbedder(
                settings.gemini_api_key,
                model=settings.embedding_model,
                dimensions=settings.embedding_dimensions,
            )
        )

    if settings.jina_api_key:
        logger.info(
            "embeddings: using Jina (jina-embeddings-v3, %dd)", settings.embedding_dimensions
        )
        return CachingEmbedder(
            JinaEmbedder(settings.jina_api_key, dimensions=settings.embedding_dimensions)
        )

    logger.info("embeddings: no provider configured, retrieval falls back to BM25-only")
    return NullEmbedder(dimensions=settings.embedding_dimensions)
