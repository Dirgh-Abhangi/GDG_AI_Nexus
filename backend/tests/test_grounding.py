"""Tests for the anti-fabrication gate (`app.agent.grounding`).

The whole module is deterministic and pure -- no LLM call, no network, no
database -- so every test here builds `RetrievalResult` / `RetrievedChunk`
objects directly and asserts against plain values. That is deliberate: the
gate is the last line of defense against a fabricated answer reaching a user,
so its behaviour must be provable without depending on model output at all.
"""

from __future__ import annotations

import pytest

from app.agent.grounding import (
    BAND_HIGH,
    BAND_MEDIUM,
    MIN_GROUNDING_SCORE,
    REFUSAL_TEMPLATE,
    WEIGHTS,
    ConfidenceWeights,
    apply_refusal_gate,
    band_for,
    build_citations,
    citation_coverage,
    compute_confidence,
    normalize_citation,
    validate_citations,
)
from app.agent.schemas import AnswerResult, Citation, ConfidenceBand, RefusalReason
from app.kb.retriever import RetrievalResult, RetrievedChunk

# --- helpers -------------------------------------------------------------


def make_chunk(
    chunk_id: str,
    *,
    text: str = "chunk text",
    bm25_norm: float = 0.5,
    cosine: float = 0.0,
    source_label: str = "Source",
    document_id: str = "doc1",
) -> RetrievedChunk:
    return RetrievedChunk(
        id=chunk_id,
        text=text,
        document_id=document_id,
        source_label=source_label,
        bm25_norm=bm25_norm,
        cosine=cosine,
    )


def make_result(*chunks: RetrievedChunk, query: str = "query") -> RetrievalResult:
    return RetrievalResult(query=query, chunks=list(chunks))


def make_answer(
    *,
    answer: str = "Some answer.",
    citations: list[str] | None = None,
    self_confidence: float = 0.5,
    answered: bool = True,
) -> AnswerResult:
    return AnswerResult(
        answer=answer,
        citations=citations or [],
        self_confidence=self_confidence,
        answered=answered,
    )


# --- normalize_citation ---------------------------------------------------


@pytest.mark.parametrize(
    "raw,expected_index",
    [
        ("C1", 0),
        ("[C1]", 0),
        ("c1", 0),
        ("[ C2 ]", 1),
        (" C2 ", 1),
        ("C1.", 0),
        ("(C1)", 0),
    ],
)
def test_normalize_citation_accepts_positional_label_variants(raw, expected_index):
    """Both the positional label (``C1``) and the raw chunk ID are accepted
    forms. Rejecting a correct citation just because of its formatting would
    trip the refusal gate on an otherwise perfectly good, grounded answer."""
    ids = ["team.aiml", "team.web"]
    assert normalize_citation(raw, ids) == ids[expected_index]


@pytest.mark.parametrize(
    "raw",
    [
        "team.aiml",
        "TEAM.AIML",
        "Team.Aiml",
        " team.aiml ",
        "[team.aiml]",
        "team.aiml.",
    ],
)
def test_normalize_citation_resolves_exact_chunk_id_case_insensitively(raw):
    ids = ["team.aiml", "team.web"]
    assert normalize_citation(raw, ids) == "team.aiml"


def test_normalize_citation_label_out_of_range_against_two_chunks_returns_none():
    ids = ["team.aiml", "team.web"]
    assert normalize_citation("C9", ids) is None


def test_normalize_citation_unknown_chunk_id_returns_none():
    ids = ["team.aiml", "team.web"]
    assert normalize_citation("no.such.chunk", ids) is None


def test_normalize_citation_empty_string_returns_none():
    assert normalize_citation("", ["team.aiml"]) is None


def test_normalize_citation_none_input_returns_none():
    assert normalize_citation(None, ["team.aiml"]) is None  # type: ignore[arg-type]


@pytest.mark.parametrize("raw", ["   ", "[]", "()", "[   ]"])
def test_normalize_citation_whitespace_or_empty_brackets_returns_none(raw):
    """After stripping brackets/whitespace nothing is left to resolve, so this
    must degrade to None rather than matching chunk index 0 by accident."""
    assert normalize_citation(raw, ["team.aiml", "team.web"]) is None


def test_normalize_citation_against_empty_retrieved_ids_returns_none():
    assert normalize_citation("C1", []) is None


# --- validate_citations ----------------------------------------------------


def test_validate_citations_splits_valid_and_invalid():
    result = make_result(make_chunk("id.a"), make_chunk("id.b"))
    valid, invalid = validate_citations(["C1", "bogus", "C2"], result)
    assert valid == ["id.a", "id.b"]
    assert invalid == ["bogus"]


def test_validate_citations_preserves_order_of_first_occurrence():
    result = make_result(make_chunk("id.a"), make_chunk("id.b"), make_chunk("id.c"))
    valid, _invalid = validate_citations(["C3", "C1", "C2"], result)
    assert valid == ["id.c", "id.a", "id.b"]


def test_validate_citations_collapses_duplicates():
    """A model citing the same chunk three times -- in whatever form -- must
    not inflate its own citation_coverage score. Coverage measures reference
    discipline across *distinct* chunks, not citation count."""
    result = make_result(make_chunk("id.a"), make_chunk("id.b"))
    valid, invalid = validate_citations(["C1", "C1", "c1", "id.a"], result)
    assert valid == ["id.a"]
    assert invalid == []


def test_validate_citations_mixed_valid_and_invalid_with_duplicates():
    result = make_result(make_chunk("id.a"), make_chunk("id.b"))
    valid, invalid = validate_citations(["C1", "bogus", "C1", "id.b", "other"], result)
    assert valid == ["id.a", "id.b"]
    assert invalid == ["bogus", "other"]


def test_validate_citations_empty_input_gives_empty_lists():
    result = make_result(make_chunk("id.a"))
    assert validate_citations([], result) == ([], [])


def test_validate_citations_none_input_treated_as_empty():
    result = make_result(make_chunk("id.a"))
    assert validate_citations(None, result) == ([], [])  # type: ignore[arg-type]


def test_validate_citations_invalid_list_keeps_raw_string_as_written():
    """The invalid list preserves the model's exact wording (not a normalized
    form), which is what lets a dashboard notice a drifting citation format
    over time -- e.g. the model starting to emit ``Ref[99]`` instead of
    ``C3``."""
    result = make_result(make_chunk("id.a"))
    _valid, invalid = validate_citations(["Ref[99]"], result)
    assert invalid == ["Ref[99]"]


# --- citation_coverage ------------------------------------------------------


def test_citation_coverage_is_one_when_all_valid():
    assert citation_coverage(["a", "b"], []) == 1.0


def test_citation_coverage_is_zero_when_none_valid():
    assert citation_coverage([], ["x", "y"]) == 0.0


def test_citation_coverage_is_half_on_one_of_two_split():
    assert citation_coverage(["a"], ["x"]) == 0.5


def test_citation_coverage_is_zero_with_no_citations_at_all():
    """No citations must not divide by zero -- it must read as zero coverage,
    the same as an answer that cited only invalid chunks."""
    assert citation_coverage([], []) == 0.0


# --- compute_confidence ------------------------------------------------------


def test_compute_confidence_all_ones_gives_exactly_one():
    assert compute_confidence(grounding_score=1.0, coverage=1.0, self_confidence=1.0) == 1.0


def test_compute_confidence_all_zeros_gives_exactly_zero():
    assert compute_confidence(grounding_score=0.0, coverage=0.0, self_confidence=0.0) == 0.0


@pytest.mark.parametrize("field", ["grounding_score", "coverage", "self_confidence"])
def test_compute_confidence_is_monotonic_in_each_signal(field):
    """Raising any one signal, holding the others fixed, must never lower the
    blended confidence -- otherwise a stronger answer could score worse than
    a weaker one on the same evidence."""
    baseline = {"grounding_score": 0.4, "coverage": 0.4, "self_confidence": 0.4}
    results = []
    for value in (0.0, 0.25, 0.5, 0.75, 1.0):
        kwargs = dict(baseline)
        kwargs[field] = value
        results.append(compute_confidence(**kwargs))
    assert results == sorted(results)


def test_compute_confidence_clamps_negative_input():
    result = compute_confidence(grounding_score=-5.0, coverage=0.5, self_confidence=0.5)
    assert 0.0 <= result <= 1.0
    assert result == compute_confidence(grounding_score=0.0, coverage=0.5, self_confidence=0.5)


def test_compute_confidence_clamps_input_above_one():
    result = compute_confidence(grounding_score=5.0, coverage=0.5, self_confidence=0.5)
    assert result == compute_confidence(grounding_score=1.0, coverage=0.5, self_confidence=0.5)


def test_compute_confidence_clamps_none_instead_of_raising():
    """A malformed ``self_confidence`` coming back from the model (missing,
    wrong type) must not crash the turn -- it degrades to zero for that
    signal instead."""
    result = compute_confidence(grounding_score=0.5, coverage=0.5, self_confidence=None)  # type: ignore[arg-type]
    assert result == compute_confidence(grounding_score=0.5, coverage=0.5, self_confidence=0.0)


def test_compute_confidence_clamps_non_numeric_string_instead_of_raising():
    result = compute_confidence(grounding_score=0.5, coverage=0.5, self_confidence="high")  # type: ignore[arg-type]
    assert result == compute_confidence(grounding_score=0.5, coverage=0.5, self_confidence=0.0)


def test_compute_confidence_respects_custom_weights():
    weights = ConfidenceWeights(grounding=1.0, citation_coverage=0.0, self_report=0.0)
    result = compute_confidence(
        grounding_score=0.5, coverage=1.0, self_confidence=1.0, weights=weights
    )
    assert result == 0.5


def test_compute_confidence_self_report_alone_cannot_reach_high_band():
    """The property that stops a confident, ungrounded answer from *looking*
    trustworthy: with zero grounding and zero citation coverage, a perfect
    self-reported confidence must still land below BAND_HIGH."""
    result = compute_confidence(grounding_score=0.0, coverage=0.0, self_confidence=1.0)
    assert result < BAND_HIGH


# --- band_for ----------------------------------------------------------


def test_band_for_at_exact_high_boundary_is_high():
    assert band_for(BAND_HIGH) is ConfidenceBand.HIGH


def test_band_for_above_high_boundary_is_high():
    assert band_for(1.0) is ConfidenceBand.HIGH


def test_band_for_just_below_high_boundary_is_medium():
    assert band_for(BAND_HIGH - 0.0001) is ConfidenceBand.MEDIUM


def test_band_for_at_exact_medium_boundary_is_medium():
    assert band_for(BAND_MEDIUM) is ConfidenceBand.MEDIUM


def test_band_for_just_below_medium_boundary_is_low():
    assert band_for(BAND_MEDIUM - 0.0001) is ConfidenceBand.LOW


def test_band_for_zero_is_low():
    assert band_for(0.0) is ConfidenceBand.LOW


# --- apply_refusal_gate ------------------------------------------------


def _healthy_retrieval(grounding: float = 0.5) -> RetrievalResult:
    return make_result(make_chunk("id.a", bm25_norm=grounding))


def test_gate_empty_retrieval_gives_no_retrieval_even_for_a_confident_cited_answer():
    answer = make_answer(answered=True, citations=["id.a"], self_confidence=0.95)
    retrieval = make_result()  # nothing retrieved

    reason = apply_refusal_gate(answer, retrieval, ["id.a"])

    assert reason is RefusalReason.NO_RETRIEVAL


def test_gate_none_answer_gives_pipeline_error():
    retrieval = _healthy_retrieval()

    reason = apply_refusal_gate(None, retrieval, [])

    assert reason is RefusalReason.PIPELINE_ERROR


def test_gate_model_declined_wins_even_with_valid_citations_and_strong_grounding():
    answer = make_answer(answered=False)
    retrieval = _healthy_retrieval(grounding=0.9)

    reason = apply_refusal_gate(answer, retrieval, ["id.a"])

    assert reason is RefusalReason.MODEL_DECLINED


def test_gate_no_valid_citations_even_with_answered_true_and_fluent_answer():
    """An unsourced claim is exactly the failure mode this whole system
    exists to prevent -- no matter how plausible or fluent the sentence
    reads, an answer with zero valid citations must be refused."""
    answer = make_answer(
        answered=True,
        answer="Absolutely, the AIML team meets every Thursday at 6pm.",
    )
    retrieval = _healthy_retrieval(grounding=0.9)

    reason = apply_refusal_gate(answer, retrieval, [])

    assert reason is RefusalReason.NO_VALID_CITATIONS


def test_gate_weak_grounding_below_min_grounding():
    answer = make_answer(answered=True)
    retrieval = _healthy_retrieval(grounding=0.05)  # below MIN_GROUNDING_SCORE

    reason = apply_refusal_gate(answer, retrieval, ["id.a"])

    assert reason is RefusalReason.WEAK_GROUNDING


def test_gate_everything_healthy_returns_none():
    answer = make_answer(answered=True)
    retrieval = _healthy_retrieval(grounding=0.5)

    reason = apply_refusal_gate(answer, retrieval, ["id.a"])

    assert reason is None


def test_gate_precedence_empty_retrieval_beats_declining_model():
    answer = make_answer(answered=False)
    retrieval = make_result()

    reason = apply_refusal_gate(answer, retrieval, [])

    assert reason is RefusalReason.NO_RETRIEVAL


def test_gate_precedence_declining_model_beats_missing_citations():
    answer = make_answer(answered=False)
    retrieval = _healthy_retrieval(grounding=0.9)

    reason = apply_refusal_gate(answer, retrieval, [])  # both trip

    assert reason is RefusalReason.MODEL_DECLINED


def test_gate_precedence_missing_citations_beats_weak_grounding():
    answer = make_answer(answered=True)
    retrieval = _healthy_retrieval(grounding=0.05)  # also weak

    reason = apply_refusal_gate(answer, retrieval, [])  # both trip

    assert reason is RefusalReason.NO_VALID_CITATIONS


def test_gate_custom_min_grounding_can_reject_what_default_would_allow():
    answer = make_answer(answered=True)
    retrieval = _healthy_retrieval(grounding=0.5)  # passes the default floor

    reason = apply_refusal_gate(answer, retrieval, ["id.a"], min_grounding=0.6)

    assert reason is RefusalReason.WEAK_GROUNDING


def test_gate_custom_min_grounding_can_allow_what_default_would_reject():
    answer = make_answer(answered=True)
    retrieval = _healthy_retrieval(grounding=0.05)  # fails the default floor

    reason = apply_refusal_gate(answer, retrieval, ["id.a"], min_grounding=0.01)

    assert reason is None


# --- build_citations -----------------------------------------------------


def test_build_citations_returns_citation_objects_with_matching_fields_in_order():
    chunk_a = make_chunk("id.a", text="Text A", source_label="Source A")
    chunk_b = make_chunk("id.b", text="Text B", source_label="Source B")
    retrieval = make_result(chunk_a, chunk_b)

    citations = build_citations(["id.b", "id.a"], retrieval)

    assert [c.chunk_id for c in citations] == ["id.b", "id.a"]
    assert citations[0] == Citation(chunk_id="id.b", source_label="Source B", text="Text B")
    assert citations[1] == Citation(chunk_id="id.a", source_label="Source A", text="Text A")


def test_build_citations_skips_ids_not_present_in_the_result():
    retrieval = make_result(make_chunk("id.a"))

    citations = build_citations(["id.a", "ghost.id"], retrieval)

    assert [c.chunk_id for c in citations] == ["id.a"]


def test_build_citations_empty_input_gives_empty_list():
    retrieval = make_result(make_chunk("id.a"))
    assert build_citations([], retrieval) == []


# --- constants sanity ----------------------------------------------------


def test_weights_total_is_positive():
    """WEIGHTS.total() is the divisor in compute_confidence -- if it were
    zero or negative every confidence score would be broken."""
    assert WEIGHTS.total() > 0


def test_band_high_is_above_band_medium():
    assert BAND_HIGH > BAND_MEDIUM


def test_min_grounding_score_is_a_fraction():
    assert 0.0 <= MIN_GROUNDING_SCORE <= 1.0


def test_refusal_template_is_non_empty_and_names_the_club_contact():
    """A refusal that offers no next step is a dead end for the user -- the
    template must point them somewhere."""
    assert REFUSAL_TEMPLATE.strip()
    assert "info@gdgoncampus.com" in REFUSAL_TEMPLATE


# --- integration-ish (still pure) -----------------------------------------


def test_good_answer_end_to_end_is_allowed_through_with_decent_confidence():
    chunk_a = make_chunk("team.aiml", text="The AIML team meets Thursdays.", bm25_norm=0.6)
    chunk_b = make_chunk("team.web", text="The Web team meets Tuesdays.", bm25_norm=0.4)
    retrieval = make_result(chunk_a, chunk_b)
    answer = make_answer(
        answer="The AIML team meets Thursdays and the Web team meets Tuesdays.",
        citations=["C1", "C2"],
        self_confidence=0.85,
        answered=True,
    )

    valid, invalid = validate_citations(answer.citations, retrieval)
    assert valid == ["team.aiml", "team.web"]
    assert invalid == []

    coverage = citation_coverage(valid, invalid)
    assert coverage == 1.0

    confidence = compute_confidence(
        grounding_score=retrieval.grounding_score,
        coverage=coverage,
        self_confidence=answer.self_confidence,
    )
    band = band_for(confidence)
    assert band in (ConfidenceBand.MEDIUM, ConfidenceBand.HIGH)

    reason = apply_refusal_gate(answer, retrieval, valid)
    assert reason is None

    citations = build_citations(valid, retrieval)
    assert [c.chunk_id for c in citations] == ["team.aiml", "team.web"]


def test_hallucinated_citation_scenario_lowers_confidence_but_is_still_allowed_through():
    """One real citation plus two invented IDs is partial citation drift, not
    total fabrication -- the surviving citation genuinely does support the
    claim, so the right behaviour is a confidence penalty, not a refusal.
    Full refusal is reserved for the case where *no* citation resolves."""
    chunk_a = make_chunk("team.aiml", text="The AIML team meets Thursdays.", bm25_norm=0.6)
    retrieval = make_result(chunk_a)
    answer = make_answer(
        answer="The AIML team meets Thursdays, led by the ghost committee.",
        citations=["C1", "team.ghost", "C99"],
        self_confidence=0.85,
        answered=True,
    )

    valid, invalid = validate_citations(answer.citations, retrieval)
    assert valid == ["team.aiml"]
    assert invalid == ["team.ghost", "C99"]

    coverage = citation_coverage(valid, invalid)
    assert coverage == pytest.approx(1 / 3)

    drifted_confidence = compute_confidence(
        grounding_score=retrieval.grounding_score,
        coverage=coverage,
        self_confidence=answer.self_confidence,
    )
    full_coverage_confidence = compute_confidence(
        grounding_score=retrieval.grounding_score,
        coverage=1.0,
        self_confidence=answer.self_confidence,
    )
    assert drifted_confidence < full_coverage_confidence

    reason = apply_refusal_gate(answer, retrieval, valid)
    assert reason is None  # one real citation survives, so it is not refused
