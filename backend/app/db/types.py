"""Custom column types.

``Embedding`` exists so one Python-side representation -- a float32 numpy array
-- works against two very different storage backends:

* **Postgres** stores a real ``vector(n)`` column, so similarity search happens
  in SQL via pgvector's ``<=>`` cosine operator.
* **SQLite** stores raw float32 bytes, which keeps the pure-logic test suite on
  an in-memory database that needs no container and runs in well under a second.

Without this, every call site would have to branch on dialect before reading or
writing an embedding, and the two paths would drift apart.
"""

from __future__ import annotations

import numpy as np
from pgvector.sqlalchemy import Vector
from sqlalchemy import LargeBinary
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator

#: Stored precision. float32 halves the storage of float64 and is well beyond
#: the precision any embedding model actually carries.
DTYPE = np.float32


class Embedding(TypeDecorator):
    """A fixed-width embedding vector, portable across Postgres and SQLite."""

    impl = LargeBinary
    cache_ok = True

    def __init__(self, dim: int) -> None:
        self.dim = dim
        super().__init__()

    def load_dialect_impl(self, dialect: Dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(Vector(self.dim))
        return dialect.type_descriptor(LargeBinary())

    def process_bind_param(self, value, dialect: Dialect):
        if value is None:
            return None
        array = np.asarray(value, dtype=DTYPE)
        if array.ndim != 1:
            raise ValueError(f"embedding must be 1-dimensional, got shape {array.shape}")
        if array.shape[0] != self.dim:
            raise ValueError(
                f"embedding has {array.shape[0]} dimensions, expected {self.dim}. "
                "A dimension mismatch usually means the embedding model or its "
                "output_dimensionality setting changed; re-embed the corpus."
            )
        if dialect.name == "postgresql":
            # pgvector's own bind processor runs after this and accepts ndarray.
            return array
        return array.tobytes()

    def process_result_value(self, value, dialect: Dialect):
        if value is None:
            return None
        if dialect.name == "postgresql":
            return np.asarray(value, dtype=DTYPE)
        # np.frombuffer returns a read-only view over the driver's buffer;
        # copy so callers can safely normalise in place.
        return np.frombuffer(value, dtype=DTYPE).copy()
