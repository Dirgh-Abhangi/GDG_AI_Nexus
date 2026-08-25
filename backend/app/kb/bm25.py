"""Pure-Python BM25 over the club knowledge base.

Deliberately not Postgres full-text search, even though the chunks already live
in Postgres. Postgres ranks with ``ts_rank_cd``, which is not BM25 and handles
very short documents poorly -- and every chunk here is a single sentence. Keeping
the lexical leg in Python also means it needs no database and no network, which
is what makes it a trustworthy fallback when the embeddings API is unavailable.

No stemming library either: at ~30 chunks a small, predictable, auditable
normaliser beats a dependency whose behaviour nobody on the team can recite.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field

#: k1 controls term-frequency saturation and keeps the usual default.
K1 = 1.5

#: b controls length normalisation, and 0.3 is deliberately below the usual 0.75.
#: This corpus is atomic one-sentence facts plus a few *intentionally* longer
#: aggregate chunks ("the club has six teams: ..."), and those aggregates are the
#: correct answer to "what teams exist?". At b=0.75 the length penalty pushed them
#: below short, barely-relevant chunks -- length normalisation was fighting the
#: chunking design rather than helping it.
B = 0.3

#: Chunks matching more of the query's distinct terms are multiplied up by
#: (matched / total) ** COVERAGE_POWER. Plain BM25 sums per-term scores, so one
#: rare term can outrank a chunk that matches everything the user asked about;
#: on this corpus that alone moved top-1 accuracy from 5/8 to 7/8. It also damps
#: out-of-scope queries, which match few query terms by definition.
COVERAGE_POWER = 1.0

#: BM25 scores are unbounded, but the refusal gate needs an *absolute* signal --
#: "is this query covered by the corpus at all?" -- not a relative ranking.
#: Squashing through score/(score+S) maps no-match to 0 and strong-match toward 1.
SATURATION = 5.0

_WORD = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")

STOPWORDS = frozenset(
    """
    a an and are as at be been being but by can could did do does doing for from
    had has have having he her him his how i if in into is it its me my of on or
    our ours out over she should so some such than that the their them then there
    these they this those to too was we were what when where which while who whom
    why will with would you your
    """.split()
)

#: Irregular forms the suffix rules below cannot reach. Small on purpose -- these
#: are the ones that actually occur in club questions ("who leads it?" against
#: "the AIML team is led by ...").
IRREGULAR = {
    "led": "lead",
    "won": "win",
    "ran": "run",
    "held": "hold",
    "began": "begin",
    "built": "build",
    "made": "make",
    "met": "meet",
    "people": "person",
}


def stem(word: str) -> str:
    """Collapse common inflections.

    Correct linguistics is not the goal; *consistency* is. As long as a query
    term and the chunk term reduce to the same string, BM25 matches them.
    """
    if word in IRREGULAR:
        return IRREGULAR[word]
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith(("sses", "shes", "ches", "xes", "zes")):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        word = word[:-1]
    if len(word) > 5 and word.endswith("ing"):
        return word[:-3]
    if len(word) > 4 and word.endswith("ed"):
        return word[:-2]
    return word


def tokenize(text: str) -> list[str]:
    """Lowercase, split on non-alphanumerics, drop stopwords, then stem.

    Stopwords are removed *before* stemming so that short function words are not
    mangled into collisions with real terms.
    """
    words = _WORD.findall((text or "").lower())
    return [stem(word) for word in words if word not in STOPWORDS and len(word) > 1]


@dataclass(slots=True)
class BM25Index:
    doc_ids: list[str] = field(default_factory=list)
    doc_lengths: list[int] = field(default_factory=list)
    term_frequencies: list[Counter[str]] = field(default_factory=list)
    document_frequency: Counter[str] = field(default_factory=Counter)
    average_length: float = 0.0

    @property
    def size(self) -> int:
        return len(self.doc_ids)

    @classmethod
    def build(cls, documents: Sequence[tuple[str, str]]) -> BM25Index:
        """``documents`` is a sequence of ``(chunk_id, text)`` pairs."""
        index = cls()
        for doc_id, text in documents:
            tokens = tokenize(text)
            counts = Counter(tokens)
            index.doc_ids.append(doc_id)
            index.doc_lengths.append(len(tokens))
            index.term_frequencies.append(counts)
            index.document_frequency.update(counts.keys())
        total = sum(index.doc_lengths)
        index.average_length = (total / len(index.doc_ids)) if index.doc_ids else 0.0
        return index

    def _idf(self, term: str) -> float:
        """Lucene-style IDF, which stays positive even for very common terms.

        The textbook BM25 IDF goes negative once a term appears in more than half
        the corpus. With ~30 one-sentence chunks that happens easily (``gdg``
        appears nearly everywhere), and a negative contribution would actively
        push the right chunk down the ranking.
        """
        df = self.document_frequency.get(term, 0)
        return math.log(1.0 + (self.size - df + 0.5) / (df + 0.5))

    def score(self, query_tokens: Sequence[str], doc_index: int) -> float:
        if self.average_length == 0:
            return 0.0
        counts = self.term_frequencies[doc_index]
        length = self.doc_lengths[doc_index]
        total = 0.0
        for term in query_tokens:
            frequency = counts.get(term, 0)
            if not frequency:
                continue
            denominator = frequency + K1 * (1 - B + B * length / self.average_length)
            total += self._idf(term) * (frequency * (K1 + 1)) / denominator
        return total

    def coverage(self, query_terms: set[str], doc_index: int) -> float:
        """Fraction of the query's distinct terms this chunk contains."""
        if not query_terms:
            return 0.0
        counts = self.term_frequencies[doc_index]
        return sum(1 for term in query_terms if counts.get(term)) / len(query_terms)

    def search(self, query: str, top_k: int = 10) -> list[tuple[str, float]]:
        """Return ``(chunk_id, score)``, best first, with zero scores dropped."""
        tokens = tokenize(query)
        if not tokens or not self.size:
            return []
        distinct = set(tokens)
        hits: list[tuple[str, float]] = []
        for i in range(self.size):
            raw = self.score(tokens, i)
            if raw <= 0.0:
                continue
            weighted = raw * (self.coverage(distinct, i) ** COVERAGE_POWER)
            if weighted > 0.0:
                hits.append((self.doc_ids[i], weighted))
        # Ties broken by chunk ID so ranking is deterministic across runs, which
        # the eval suite depends on.
        hits.sort(key=lambda pair: (-pair[1], pair[0]))
        return hits[:top_k]


def normalize_score(raw: float, saturation: float = SATURATION) -> float:
    """Squash an unbounded BM25 score into 0..1 for the refusal gate."""
    if raw <= 0:
        return 0.0
    return raw / (raw + saturation)
