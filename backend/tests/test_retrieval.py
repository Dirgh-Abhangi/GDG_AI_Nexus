"""Tests for the retrieval layer: BM25, the entity gazetteer, RRF fusion, and
the end-to-end eval against ``tests/eval/retrieval_cases.yaml``.

Everything above the ``# --- DB-backed retrievers ---`` marker is pure Python:
no database, no network, index built straight from ``app.kb.club_data``. That
is deliberate -- it is what makes this suite trustworthy as a fallback check
even when Postgres and the embeddings API are both unavailable, which is
exactly the scenario the retrieval layer itself is designed to survive.

``BM25Retriever`` and ``HybridRetriever`` need a ``ChunkStore``, which loads
from the database, so those are marked ``pg`` and skipped by default. The
module-level ``get_chunk_store()`` singleton is never used here -- every test
builds its own ``ChunkStore`` so no state leaks between tests.

Run with:  pytest tests/test_retrieval.py -q
Run the DB-backed subset with:  pytest tests/test_retrieval.py -m pg -q
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import yaml

from app.db.models import EMBEDDING_DIM
from app.kb import club_data
from app.kb.bm25 import BM25Index, normalize_score, stem, tokenize
from app.kb.entities import MIN_ALIAS_LENGTH, Gazetteer, normalize
from app.kb.retriever import (
    WEIGHT_BM25,
    WEIGHT_ENTITY,
    BM25Retriever,
    ChunkStore,
    HybridRetriever,
    RetrievalResult,
    RetrievedChunk,
    reciprocal_rank_fusion,
)
from app.llm.embeddings import Embedder, EmbeddingUnavailable

CASES_PATH = Path(__file__).parent / "eval" / "retrieval_cases.yaml"


# =============================================================================
# tokenizer / stemming
# =============================================================================


def test_tokenize_lowercases_and_drops_stopwords():
    assert tokenize("What Teams Does The Club Have?") == ["team", "club"]


def test_tokenize_drops_single_characters():
    """A lone letter matches almost anything by accident and would just add
    noise to every score."""
    assert "a" not in tokenize("a b c team")


def test_tokenize_query_and_statement_share_the_lead_tokens():
    """This is what makes "who leads it?" answerable at all: the question and
    the chunk that answers it must reduce to the same token set even though
    they use different tenses and word order."""
    query_tokens = tokenize("Who leads the AIML team?")
    chunk_tokens = tokenize("the AIML team is led by")
    assert set(query_tokens) == set(chunk_tokens) == {"lead", "aiml", "team"}


@pytest.mark.parametrize(
    ("word", "expected"),
    [
        ("teams", "team"),
        ("events", "event"),
        ("workshops", "workshop"),
        ("led", "lead"),  # irregular -- no suffix rule reaches this
        ("won", "win"),  # irregular
    ],
)
def test_stem_collapses_common_inflections(word, expected):
    assert stem(word) == expected


def test_stem_is_a_no_op_on_words_already_in_base_form():
    assert stem("cloud") == "cloud"
    assert stem("design") == "design"


# =============================================================================
# BM25 scoring
# =============================================================================


def _build_club_index() -> BM25Index:
    chunks = club_data.build_chunks()
    return BM25Index.build([(chunk.id, chunk.text) for chunk in chunks])


def test_query_matching_nothing_scores_zero_and_returns_empty():
    index = _build_club_index()
    assert index.search("xyzzy nonexistent gibberish quokka", top_k=5) == []


def test_empty_query_returns_empty():
    index = _build_club_index()
    assert index.search("", top_k=5) == []


def test_results_are_sorted_descending_by_score():
    index = _build_club_index()
    hits = index.search("team club event workshop", top_k=10)
    scores = [score for _, score in hits]
    assert scores == sorted(scores, reverse=True)


def test_top_k_is_respected():
    index = _build_club_index()
    hits = index.search("club team event", top_k=2)
    assert len(hits) <= 2


def test_top_k_larger_than_matches_returns_all_matches():
    index = _build_club_index()
    hits = index.search("AIML", top_k=100)
    assert 0 < len(hits) < 100


def test_ranking_is_deterministic_across_repeated_builds():
    """The eval suite depends on this: the same corpus and query must always
    produce the same ordering, run after run."""
    documents = [(chunk.id, chunk.text) for chunk in club_data.build_chunks()]
    first = BM25Index.build(documents).search("club team event", top_k=10)
    second = BM25Index.build(documents).search("club team event", top_k=10)
    assert first == second


def test_ties_are_broken_by_chunk_id():
    """Two documents with genuinely identical text must not have their
    relative order depend on dict/set iteration order."""
    index = BM25Index.build([("z.dup", "same text here"), ("a.dup", "same text here")])
    hits = index.search("same text here", top_k=2)
    assert [doc_id for doc_id, _ in hits] == ["a.dup", "z.dup"]


def test_normalize_score_maps_zero_to_zero():
    assert normalize_score(0.0) == 0.0
    assert normalize_score(-3.0) == 0.0


def test_normalize_score_is_strictly_increasing():
    values = [0.1, 1.0, 5.0, 25.0, 1000.0]
    normalized = [normalize_score(v) for v in values]
    assert normalized == sorted(normalized)
    assert len(set(normalized)) == len(normalized)


def test_normalize_score_stays_below_one_for_any_finite_input():
    for raw in (1.0, 100.0, 1_000_000.0, 1e12):
        assert 0.0 < normalize_score(raw) < 1.0


# =============================================================================
# coverage weighting
# =============================================================================


def test_coverage_weighting_favors_full_query_match_over_a_rarer_partial_one():
    """A tiny synthetic corpus reproducing the exact effect noted in
    app/kb/bm25.py: plain (unweighted) BM25 sums per-term scores, so a document
    repeating one rare query term can out-score a document that actually
    covers every term the user asked about. Coverage weighting is what fixes
    that, and it is the single change that moved top-1 accuracy on the real
    corpus from 5/8 to 7/8.
    """
    documents = [
        # Contains only "python", but repeated -- and "python" is rare in this
        # corpus (only this doc has it), so its raw BM25 score is high.
        ("rare_only", "python python python python python python"),
        # Contains both query terms once each.
        ("both_terms", "python data"),
        # Filler so "data" is common (low idf) and doesn't inflate both_terms.
        ("filler1", "data data data"),
        ("filler2", "data science team"),
        ("filler3", "data engineering pipeline"),
        ("filler4", "data warehouse design"),
    ]
    index = BM25Index.build(documents)

    rare_idx = index.doc_ids.index("rare_only")
    both_idx = index.doc_ids.index("both_terms")
    query_terms = {"python", "data"}

    # Without coverage weighting, the rarer-but-partial match wins.
    raw_rare = index.score(["python", "data"], rare_idx)
    raw_both = index.score(["python", "data"], both_idx)
    assert raw_rare > raw_both, "test setup must reproduce the failure mode being fixed"

    # Coverage weighting flips that: matching every query term wins instead.
    hits = index.search("python data", top_k=6)
    assert hits[0][0] == "both_terms"
    assert index.coverage(query_terms, both_idx) == 1.0
    assert index.coverage(query_terms, rare_idx) == 0.5


def test_coverage_is_zero_for_empty_query_terms():
    index = _build_club_index()
    assert index.coverage(set(), 0) == 0.0


# =============================================================================
# Gazetteer
# =============================================================================


def test_matches_finds_an_alias_present_in_the_query():
    gaz = Gazetteer.build([("team.aiml", ("AIML", "Rahul Sharma"))])
    hits = gaz.matches("Who leads the AIML team?")
    assert hits == {"aiml": {"team.aiml"}}


def test_matches_is_case_and_punctuation_insensitive():
    gaz = Gazetteer.build([("team.cybersecurity", ("Cyber Security",))])
    assert "cyber security" in gaz.matches("who's in charge of CYBER-SECURITY?")


def test_matches_returns_empty_for_no_alias_in_query():
    gaz = Gazetteer.build([("team.aiml", ("AIML",))])
    assert gaz.matches("what time does the library close") == {}


def test_rank_orders_by_number_of_aliases_matched():
    gaz = Gazetteer.build([("chunk_c", ("alpha", "beta")), ("chunk_d", ("gamma",))])
    assert gaz.rank("alpha beta gamma") == ["chunk_c", "chunk_d"]


def test_rank_breaks_ties_by_alias_specificity():
    """Naming one chunk with a long, specific alias is stronger evidence than
    naming another with a short generic one, even when both match once."""
    gaz = Gazetteer.build([("chunk_a", ("foo bar baz",)), ("chunk_b", ("foo",))])
    assert gaz.rank("foo bar baz") == ["chunk_a", "chunk_b"]


def test_normalize_padding_prevents_a_substring_false_positive():
    """A false entity boost is worse than none: the alias "design" must not
    fire on "designation" just because one is a substring of the other."""
    gaz = Gazetteer.build([("team.design", ("Design",))])
    assert gaz.matches("what is the designation of the lead") == {}
    # Sanity check: the alias would match a query that actually names it.
    assert gaz.matches("who leads the design team") == {"design": {"team.design"}}


def test_normalize_pads_with_spaces():
    assert normalize("Design!") == " design "


def test_aliases_shorter_than_min_length_are_excluded():
    gaz = Gazetteer.build([("chunk_e", ("ai", "AIML"))])
    assert "ai" not in gaz.alias_to_chunks
    assert "aiml" in gaz.alias_to_chunks
    assert len("ai") < MIN_ALIAS_LENGTH


def test_gazetteer_size_counts_distinct_normalized_aliases():
    gaz = Gazetteer.build([("a", ("Foo", "foo")), ("b", ("Bar",))])
    assert gaz.size == 2  # "Foo" and "foo" normalize to the same alias


# =============================================================================
# Reciprocal Rank Fusion
# =============================================================================


def test_rrf_prefers_a_document_ranked_first_in_both_lists():
    fused = reciprocal_rank_fusion([["a", "b"], ["a", "c"]])
    assert fused["a"] > fused["b"]
    assert fused["a"] > fused["c"]


def test_rrf_absence_from_a_list_contributes_nothing_not_a_penalty():
    """A doc missing from one ranking should score exactly as if that ranking
    had never been fused in at all -- not be pushed down for the omission."""
    with_two_lists = reciprocal_rank_fusion([["a", "b"], ["a"]])
    with_one_list = reciprocal_rank_fusion([["a", "b"]])
    assert with_two_lists["b"] == with_one_list["b"]


def test_rrf_weights_scale_contributions():
    fused = reciprocal_rank_fusion([["a"], ["b"]], weights=[1.0, 2.0])
    # Both are rank 1 in their own list, so the higher weight must win.
    assert fused["b"] > fused["a"]


def test_rrf_handles_an_empty_ranking_list():
    fused = reciprocal_rank_fusion([["a", "b"], []])
    assert fused == {"a": pytest.approx(1 / 61), "b": pytest.approx(1 / 62)}


def test_rrf_document_in_all_three_lists_scores_highest():
    fused = reciprocal_rank_fusion(
        [["a", "b", "c"], ["b", "a", "c"], ["c", "b", "a"]],
    )
    assert max(fused, key=fused.get) == "b"  # rank 1, 2, 2 -- best combined


def test_rrf_k_dampens_the_score():
    small_k = reciprocal_rank_fusion([["a"]], k=1)
    large_k = reciprocal_rank_fusion([["a"]], k=1000)
    assert small_k["a"] > large_k["a"]


# =============================================================================
# grounding score (pure dataclass behaviour, no DB needed)
# =============================================================================


def test_grounding_score_is_the_max_of_bm25_and_cosine():
    """Either signal being strong is sufficient evidence; averaging would let
    a zero from an unavailable leg drag a genuinely good match down."""
    chunk = RetrievedChunk(
        id="x", text="t", document_id="d", source_label="s", bm25_norm=0.3, cosine=0.7
    )
    assert chunk.grounding_score == 0.7


def test_grounding_score_zero_when_both_signals_zero():
    chunk = RetrievedChunk(id="x", text="t", document_id="d", source_label="s")
    assert chunk.grounding_score == 0.0


def test_retrieval_result_grounding_score_is_zero_for_empty_result():
    assert RetrievalResult(query="anything").grounding_score == 0.0


def test_retrieval_result_grounding_score_is_the_best_chunk():
    result = RetrievalResult(
        query="q",
        chunks=[
            RetrievedChunk(id="a", text="t", document_id="d", source_label="s", bm25_norm=0.2),
            RetrievedChunk(id="b", text="t", document_id="d", source_label="s", cosine=0.9),
        ],
    )
    assert result.grounding_score == 0.9


# =============================================================================
# the eval -- the milestone's acceptance bar
# =============================================================================


def _load_cases() -> dict:
    with CASES_PATH.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def _eval_top_k(index: BM25Index, gazetteer: Gazetteer, query: str, top_k: int = 5) -> list[str]:
    """Fuse the BM25 ranking with the entity ranking, mirroring what
    HybridRetriever does minus the dense leg -- exactly the two signals this
    offline suite can exercise with no database and no network."""
    candidates = max(top_k * 3, top_k)
    bm25_ranking = [chunk_id for chunk_id, _ in index.search(query, top_k=candidates)]
    entity_ranking = gazetteer.rank(query)
    fused = reciprocal_rank_fusion([bm25_ranking, entity_ranking], [WEIGHT_BM25, WEIGHT_ENTITY])
    return sorted(fused, key=lambda cid: (-fused[cid], cid))[:top_k]


def test_recall_at_5_is_perfect():
    """The milestone's acceptance bar: every in-scope query must surface its
    correct chunk somewhere in the top 5, with no misses at all."""
    cases = _load_cases()["in_scope"]
    chunks = club_data.build_chunks()
    index = BM25Index.build([(chunk.id, chunk.text) for chunk in chunks])
    gazetteer = Gazetteer.build([(chunk.id, chunk.entity_refs) for chunk in chunks])

    failures = []
    for case in cases:
        expected = set(case.get("acceptable") or [case["expect"]])
        top5 = _eval_top_k(index, gazetteer, case["query"])
        if expected.isdisjoint(top5):
            failures.append((case["query"], sorted(expected), top5))

    if failures:
        report = "\n".join(
            f"  - {query!r}: expected one of {expected}, got top5={top5}"
            for query, expected, top5 in failures
        )
        pytest.fail(f"{len(failures)}/{len(cases)} queries missed recall@5:\n{report}")

    assert len(failures) == 0


def test_top1_accuracy_meets_bar():
    """Informational: top-1 is what the dense leg (added in the hybrid
    retriever) is there to improve further, so the bar here is lower than
    recall@5's 100% -- 70% is what lexical + entity matching alone achieves."""
    cases = _load_cases()["in_scope"]
    chunks = club_data.build_chunks()
    index = BM25Index.build([(chunk.id, chunk.text) for chunk in chunks])
    gazetteer = Gazetteer.build([(chunk.id, chunk.entity_refs) for chunk in chunks])

    correct = 0
    misses = []
    for case in cases:
        top5 = _eval_top_k(index, gazetteer, case["query"])
        acceptable = set(case.get("acceptable") or [case["expect"]])
        if top5 and top5[0] in acceptable:
            correct += 1
        else:
            misses.append((case["query"], sorted(acceptable), top5[:1]))

    accuracy = correct / len(cases)
    if misses:
        report = "\n".join(
            f"  - {query!r}: expected top1 in {expect}, got {got}" for query, expect, got in misses
        )
        print(f"\ntop-1 accuracy {accuracy:.1%} ({correct}/{len(cases)}); misses:\n{report}")

    assert accuracy >= 0.70, f"top-1 accuracy {accuracy:.1%} fell below the 70% bar"


def test_out_of_scope_queries_score_low_or_return_nothing():
    """Purely lexical retrieval cannot fully separate out-of-scope queries
    that happen to share vocabulary with the corpus -- e.g. "who won IPL
    2024" partially matches "won the Best Community Award at DevFest 2024"
    on the shared word "won". That's a known limitation of this score alone,
    which is exactly why M3 layers citation validation and an `answered` flag
    on top of retrieval rather than relying on a BM25 threshold by itself.
    """
    cases = _load_cases()["out_of_scope"]
    index = _build_club_index()

    for case in cases:
        hits = index.search(case["query"], top_k=5)
        if not hits:
            continue
        top_score = normalize_score(hits[0][1])
        assert top_score < 0.5, (
            f"out-of-scope query {case['query']!r} scored too high: {top_score:.3f} (hits={hits})"
        )


def test_eval_file_has_the_required_minimum_coverage():
    """Guards the fixture itself so a future edit can't quietly shrink
    coverage below the milestone's bar."""
    data = _load_cases()
    assert len(data["in_scope"]) >= 25
    assert len(data["out_of_scope"]) >= 8


def test_eval_cases_reference_real_chunk_ids():
    """A typo in the fixture would silently make a case unwinnable -- fail
    loudly here instead of the eval quietly under-scoring."""
    valid_ids = {chunk.id for chunk in club_data.build_chunks()}
    for case in _load_cases()["in_scope"]:
        assert case["expect"] in valid_ids, f"unknown chunk id: {case['expect']!r}"
        for acceptable_id in case.get("acceptable") or []:
            assert acceptable_id in valid_ids, f"unknown chunk id: {acceptable_id!r}"


# =============================================================================
# DB-backed retrievers -- need a ChunkStore, which loads from Postgres.
# =============================================================================


class _RaisingEmbedder:
    """A fake Embedder that always reports the embeddings API as unavailable,
    so HybridRetriever's degradation path can be exercised with no network."""

    model = "fake-raising"
    dimensions = EMBEDDING_DIM

    async def embed_documents(self, texts):
        raise EmbeddingUnavailable("fake provider is down")

    async def embed_query(self, text: str) -> np.ndarray:
        raise EmbeddingUnavailable("fake provider is down")

    async def aclose(self) -> None:
        return None


class _DeterministicEmbedder:
    """A fake Embedder returning a fixed unit vector, so dense search can be
    exercised deterministically without a real embeddings provider."""

    model = "fake-deterministic"
    dimensions = EMBEDDING_DIM

    async def embed_documents(self, texts):
        return [self._vector() for _ in texts]

    async def embed_query(self, text: str) -> np.ndarray:
        return self._vector()

    async def aclose(self) -> None:
        return None

    @staticmethod
    def _vector() -> np.ndarray:
        vector = np.zeros(EMBEDDING_DIM, dtype=np.float32)
        vector[0] = 1.0
        return vector


def _assert_is_embedder(candidate: Embedder) -> None:
    """Sanity check the fakes actually satisfy the Protocol they stand in for."""
    assert hasattr(candidate, "embed_query")
    assert hasattr(candidate, "model")


@pytest.mark.pg
class TestBM25Retriever:
    async def test_retrieve_populates_score_fields_and_marks_lexical_only(self):
        store = ChunkStore()
        retriever = BM25Retriever(store=store)

        result = await retriever.retrieve("Who leads the AIML team?")

        assert result.chunks, "expected at least one hit against the seeded corpus"
        top = result.chunks[0]
        assert top.id in {"team.aiml", "team.overview", "team.aiml_about"}
        assert top.bm25_score > 0.0
        assert 0.0 < top.bm25_norm < 1.0
        assert top.rank == 1
        assert result.dense_used is False
        assert result.degraded_reason  # BM25Retriever always says why it's lexical-only

    async def test_retrieve_ranks_are_sequential_and_top_k_respected(self):
        store = ChunkStore()
        retriever = BM25Retriever(store=store)

        result = await retriever.retrieve("club team event", top_k=3)

        assert len(result.chunks) <= 3
        assert [chunk.rank for chunk in result.chunks] == list(range(1, len(result.chunks) + 1))

    async def test_retrieve_returns_no_chunks_for_an_unmatched_query(self):
        store = ChunkStore()
        retriever = BM25Retriever(store=store)

        result = await retriever.retrieve("xyzzy nonexistent gibberish quokka")

        assert result.chunks == []
        assert result.grounding_score == 0.0


@pytest.mark.pg
class TestHybridRetrieverDegradation:
    async def test_degrades_to_lexical_when_embeddings_unavailable(self):
        """The acceptance requirement: the BM25 floor holds when the
        embeddings API is down."""
        _assert_is_embedder(_RaisingEmbedder())
        store = ChunkStore()
        retriever = HybridRetriever(store=store, embedder=_RaisingEmbedder())

        result = await retriever.retrieve("Who leads the AIML team?")

        assert result.chunks, "lexical results must still come back"
        assert result.dense_used is False
        assert result.degraded_reason
        assert "unavailable" in result.degraded_reason.lower()
        # The lexical floor: BM25 signal is still populated on the results.
        assert any(chunk.bm25_norm > 0.0 for chunk in result.chunks)

    async def test_degraded_result_still_ranks_by_bm25_alone(self):
        store = ChunkStore()
        retriever = HybridRetriever(store=store, embedder=_RaisingEmbedder())

        result = await retriever.retrieve("Who leads the AIML team?")

        assert result.chunks[0].id == "team.aiml"

    async def test_dense_leg_used_when_embeddings_exist_or_explains_why_not(self):
        """The DB may or may not have chunk embeddings stored (M2's embed step
        is a separate operation from seeding). Handle both: if it does,
        dense_used must be True; if not, degraded_reason must say so rather
        than silently pretending the dense leg ran."""
        store = ChunkStore()
        retriever = HybridRetriever(store=store, embedder=_DeterministicEmbedder())

        result = await retriever.retrieve("Who leads the AIML team?")

        if result.dense_used:
            assert result.degraded_reason is None
            assert any(chunk.cosine != 0.0 for chunk in result.chunks)
        else:
            assert result.degraded_reason is not None
            assert "embedding" in result.degraded_reason.lower()
