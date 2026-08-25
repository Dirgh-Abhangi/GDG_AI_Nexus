"""Tests for the tuner's scoring functions.

Collection needs real credentials, but the search does not: it reads recorded
samples. These build synthetic ones so the objective functions are verified
without spending anything, which is the whole reason collect and search are
separate commands.
"""

from __future__ import annotations

import pytest

from app.agent.grounding import ConfidenceWeights
from scripts.tune import Sample, band_score, threshold_score


def sample(
    *,
    kind: str = "grounded",
    grounding_score: float = 0.6,
    coverage: float = 1.0,
    self_confidence: float = 0.9,
    refused: bool = False,
    correct: bool = True,
) -> Sample:
    return Sample(
        query="q",
        kind=kind,
        grounding_score=grounding_score,
        coverage=coverage,
        self_confidence=self_confidence,
        refused=refused,
        refusal_reason=None,
        correct=correct,
    )


# --- band scoring ---------------------------------------------------------


def test_band_score_rewards_confident_correct_answers():
    samples = [sample(grounding_score=0.9, coverage=1.0, self_confidence=0.95)] * 4
    assert band_score(samples, ConfidenceWeights()) == 1.0


def test_band_score_punishes_confident_wrong_answers():
    """A wrong answer displayed as HIGH is worse than one displayed as LOW: the
    band is the only signal telling a user how much to trust what they read."""
    samples = [sample(grounding_score=0.95, coverage=1.0, self_confidence=1.0, correct=False)] * 4
    assert band_score(samples, ConfidenceWeights()) == 0.0


def test_band_score_rewards_low_band_on_wrong_answers():
    samples = [sample(grounding_score=0.05, coverage=0.2, self_confidence=0.1, correct=False)] * 3
    assert band_score(samples, ConfidenceWeights()) == 1.0


def test_band_score_ignores_refused_turns():
    """A refusal has no band to be right or wrong about."""
    samples = [sample(refused=True, correct=False)] * 3
    assert band_score(samples, ConfidenceWeights()) == 0.0


def test_band_score_handles_an_empty_set():
    assert band_score([], ConfidenceWeights()) == 0.0


def test_weights_change_the_score():
    """If weights made no difference the grid search would be theatre."""
    samples = [
        sample(grounding_score=0.1, coverage=1.0, self_confidence=1.0, correct=False),
        sample(grounding_score=0.1, coverage=1.0, self_confidence=1.0, correct=False),
    ]
    trusting = ConfidenceWeights(grounding=0.0, citation_coverage=0.0, self_report=1.0)
    grounded = ConfidenceWeights(grounding=1.0, citation_coverage=0.0, self_report=0.0)
    assert band_score(samples, grounded) > band_score(samples, trusting)


# --- threshold scoring ----------------------------------------------------


def test_threshold_counts_out_of_scope_left_above_the_floor():
    samples = [
        sample(kind="out_of_scope", grounding_score=0.5, correct=False),
        sample(kind="out_of_scope", grounding_score=0.05, correct=True),
    ]
    _, kept, dropped = threshold_score(samples, 0.1)
    assert kept == 1
    assert dropped == 0


def test_threshold_counts_good_answers_it_would_reject():
    samples = [sample(grounding_score=0.2, correct=True)]
    _, kept, dropped = threshold_score(samples, 0.5)
    assert dropped == 1


def test_threshold_penalises_losing_good_answers_more_than_keeping_bad_ones():
    """Otherwise the search would converge on a threshold that refuses
    everything, which scores perfectly on refusals and is useless."""
    samples = [
        sample(grounding_score=0.3, correct=True),
        sample(kind="out_of_scope", grounding_score=0.3, correct=False),
    ]
    permissive, _, _ = threshold_score(samples, 0.0)
    strict, _, _ = threshold_score(samples, 0.9)
    assert permissive > strict


@pytest.mark.parametrize("threshold", [0.0, 0.1, 0.3, 0.6])
def test_threshold_score_stays_bounded(threshold):
    samples = [
        sample(grounding_score=0.4, correct=True),
        sample(kind="out_of_scope", grounding_score=0.2, correct=True),
    ]
    score, _, _ = threshold_score(samples, threshold)
    assert -2.0 <= score <= 1.0


def test_search_finds_grounding_heavy_weights_when_self_report_lies():
    """The scenario the blend exists for: a model confidently wrong about
    ungrounded answers. A good search must down-weight its self-report."""
    samples = [
        sample(grounding_score=0.05, coverage=0.1, self_confidence=0.99, correct=False)
        for _ in range(5)
    ] + [
        sample(grounding_score=0.9, coverage=1.0, self_confidence=0.99, correct=True)
        for _ in range(5)
    ]

    trusting = ConfidenceWeights(grounding=0.1, citation_coverage=0.1, self_report=0.8)
    balanced = ConfidenceWeights(grounding=0.6, citation_coverage=0.2, self_report=0.2)
    assert band_score(samples, balanced) > band_score(samples, trusting)
