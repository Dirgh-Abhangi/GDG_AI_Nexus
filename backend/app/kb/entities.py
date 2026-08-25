"""Entity gazetteer for the retrieval entity boost.

Every chunk carries ``entity_refs`` -- the names it is about, plus the aliases a
user might actually type (``AIML`` also answers to ``AI/ML`` and
``Machine Learning``). This module inverts that into alias -> chunk lookup.

The point is precision that BM25 cannot express. "Who leads cybersecurity?" and
"Who leads the Cybersecurity team?" should both land on ``team.cybersecurity``
regardless of how the surrounding words happen to score, because the query names
the entity outright.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

_NON_WORD = re.compile(r"[^a-z0-9]+")

#: Aliases shorter than this are ignored. Two-character fragments match almost
#: any query by accident, and a false entity boost is worse than none.
MIN_ALIAS_LENGTH = 3


def normalize(text: str) -> str:
    """Lowercase and collapse punctuation to single spaces.

    Padded with spaces so a substring test cannot match across a word boundary --
    without that, ``design`` would fire on ``designation``.
    """
    return f" {_NON_WORD.sub(' ', (text or '').lower()).strip()} "


@dataclass(slots=True)
class Gazetteer:
    #: normalized alias -> chunk IDs that declare it
    alias_to_chunks: dict[str, set[str]] = field(default_factory=dict)

    @classmethod
    def build(cls, chunks: Iterable[tuple[str, Sequence[str]]]) -> Gazetteer:
        """``chunks`` is ``(chunk_id, entity_refs)`` pairs."""
        gazetteer = cls()
        for chunk_id, refs in chunks:
            for ref in refs or ():
                alias = normalize(ref).strip()
                if len(alias) < MIN_ALIAS_LENGTH:
                    continue
                gazetteer.alias_to_chunks.setdefault(alias, set()).add(chunk_id)
        return gazetteer

    @property
    def size(self) -> int:
        return len(self.alias_to_chunks)

    def matches(self, query: str) -> dict[str, set[str]]:
        """Aliases present in ``query``, mapped to the chunks that declare them."""
        haystack = normalize(query)
        found: dict[str, set[str]] = {}
        for alias, chunk_ids in self.alias_to_chunks.items():
            if f" {alias} " in haystack:
                found[alias] = chunk_ids
        return found

    def rank(self, query: str) -> list[str]:
        """Chunk IDs ordered by how many of their aliases the query names.

        Returned as a ranking rather than a score so it can be fused with the
        BM25 and dense rankings by the same reciprocal-rank formula, instead of
        needing a hand-tuned weight on an incomparable scale.
        """
        hits = self.matches(query)
        if not hits:
            return []

        counts: dict[str, int] = {}
        specificity: dict[str, int] = {}
        for alias, chunk_ids in hits.items():
            for chunk_id in chunk_ids:
                counts[chunk_id] = counts.get(chunk_id, 0) + 1
                # A long alias naming one chunk ("intro to genai workshop") is
                # far stronger evidence than a short generic one ("design").
                specificity[chunk_id] = max(specificity.get(chunk_id, 0), len(alias))

        return sorted(
            counts,
            key=lambda chunk_id: (-counts[chunk_id], -specificity[chunk_id], chunk_id),
        )
