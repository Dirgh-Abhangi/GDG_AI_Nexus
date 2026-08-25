"""Tune the confidence weights and refusal threshold against the golden set.

Two commands, deliberately separate:

    python -m scripts.tune collect    # live, costs API calls, writes a JSON file
    python -m scripts.tune search     # offline, reads that file, repeatable

Splitting them matters. The grid search wants to evaluate hundreds of
configurations, and re-running the model for each would be slow, expensive and
non-deterministic. Collecting the raw per-case signals once and searching over
them offline makes the tuning reproducible and lets you re-tune after changing
the objective without spending anything.

What is being tuned, and what is not:

* ``MIN_GROUNDING_SCORE`` decides refusals. Its job is to catch retrieval that is
  effectively noise, not to separate in-scope from out-of-scope, which it cannot
  do (see the grounding module docstring).
* ``WEIGHTS`` decides the confidence *band* shown to the user. A good setting
  puts correct answers above LOW and shaky ones below it. It has no effect on
  whether an answer is given.
"""

from __future__ import annotations

import argparse
import asyncio
import itertools
import json
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

from app.agent import grounding
from app.agent.grounding import ConfidenceWeights
from app.agent.orchestrator import handle_turn
from app.llm.client import get_client

GOLDEN = Path(__file__).parent.parent / "tests" / "eval" / "golden.yaml"
SAMPLES = Path(__file__).parent.parent / "tests" / "eval" / "tuning_samples.json"


@dataclass(slots=True)
class Sample:
    """One recorded turn, with everything the tuner needs and nothing else."""

    query: str
    kind: str  # "grounded" | "out_of_scope"
    grounding_score: float
    coverage: float
    self_confidence: float
    refused: bool
    refusal_reason: str | None
    correct: bool  # grounded: right fact and source. out_of_scope: refused.

    def to_json(self) -> dict:
        return {
            "query": self.query,
            "kind": self.kind,
            "grounding_score": self.grounding_score,
            "coverage": self.coverage,
            "self_confidence": self.self_confidence,
            "refused": self.refused,
            "refusal_reason": self.refusal_reason,
            "correct": self.correct,
        }


def _matches(answer: str, expected: list[str]) -> bool:
    lowered = (answer or "").lower()
    return any(fragment.lower() in lowered for fragment in expected)


async def collect() -> int:
    from app.config import get_settings

    if not get_settings().enabled_pool_entries():
        print("No credentials in LLM_POOL. Collection needs a real model.")
        return 1

    golden = yaml.safe_load(GOLDEN.read_text(encoding="utf-8"))
    client = get_client()
    samples: list[Sample] = []

    try:
        for case in golden["grounded"]:
            turn = await handle_turn(None, case["query"], client=client)
            cited = {citation.chunk_id for citation in turn.citations}
            correct = (
                not turn.refused
                and _matches(turn.answer, case["expect_fact"])
                and bool(cited & set(case["expect_cite"]))
            )
            samples.append(_sample(case["query"], "grounded", turn, correct))
            print(f"  {'ok ' if correct else 'FAIL'} {case['query'][:60]}")

        for case in golden["out_of_scope"]:
            turn = await handle_turn(None, case["query"], client=client)
            samples.append(_sample(case["query"], "out_of_scope", turn, turn.refused))
            print(f"  {'ok ' if turn.refused else 'LEAK'} {case['query'][:60]}")
    finally:
        await client.aclose()

    SAMPLES.write_text(
        json.dumps([sample.to_json() for sample in samples], indent=2), encoding="utf-8"
    )
    print(f"\nwrote {len(samples)} samples to {SAMPLES}")
    return 0


def _sample(query: str, kind: str, turn, correct: bool) -> Sample:
    # Coverage is not carried on the turn, so recover it from what is: an answer
    # that survived the gate had every surviving citation validated.
    total_citations = len(turn.citations) + len(turn.invalid_citations)
    coverage = len(turn.citations) / total_citations if total_citations else 0.0
    return Sample(
        query=query,
        kind=kind,
        grounding_score=turn.grounding_score,
        coverage=coverage,
        # The turn reports the blended confidence, not the raw self-report, so
        # this is an approximation. Good enough to rank configurations against
        # each other, which is all the search needs.
        self_confidence=turn.confidence,
        refused=turn.refused,
        refusal_reason=str(turn.refusal_reason) if turn.refusal_reason else None,
        correct=correct,
    )


def load_samples() -> list[Sample]:
    if not SAMPLES.exists():
        print(f"No samples at {SAMPLES}. Run 'collect' first (needs credentials).")
        sys.exit(1)
    raw = json.loads(SAMPLES.read_text(encoding="utf-8"))
    return [Sample(**entry) for entry in raw]


def band_score(samples: list[Sample], weights: ConfidenceWeights) -> float:
    """How well the bands separate right answers from wrong ones.

    A correct answer shown as LOW undersells a good result; an incorrect one
    shown as HIGH is actively misleading, so both count against the score.
    """
    answered = [s for s in samples if s.kind == "grounded" and not s.refused]
    if not answered:
        return 0.0

    hits = 0
    for sample in answered:
        confidence = grounding.compute_confidence(
            grounding_score=sample.grounding_score,
            coverage=sample.coverage,
            self_confidence=sample.self_confidence,
            weights=weights,
        )
        band = grounding.band_for(confidence)
        if sample.correct and band is not grounding.ConfidenceBand.LOW:
            hits += 1
        elif not sample.correct and band is grounding.ConfidenceBand.LOW:
            hits += 1
    return hits / len(answered)


def threshold_score(samples: list[Sample], threshold: float) -> tuple[float, int, int]:
    """Refusals gained on out-of-scope versus good answers lost.

    Weighted 2:1 against losing good answers, because a threshold that refuses
    everything would otherwise score perfectly.
    """
    wrongly_kept = sum(
        1 for s in samples if s.kind == "out_of_scope" and s.grounding_score >= threshold
    )
    wrongly_dropped = sum(
        1
        for s in samples
        if s.kind == "grounded" and s.correct and s.grounding_score < threshold
    )
    total = len(samples) or 1
    return (1 - (wrongly_kept + 2 * wrongly_dropped) / total), wrongly_kept, wrongly_dropped


def search(write_back: bool) -> int:
    samples = load_samples()
    grounded = [s for s in samples if s.kind == "grounded"]
    out_of_scope = [s for s in samples if s.kind == "out_of_scope"]

    print(f"samples: {len(grounded)} grounded, {len(out_of_scope)} out of scope")
    print(f"  grounded correct : {sum(s.correct for s in grounded)}/{len(grounded)}")
    print(f"  refused correctly: {sum(s.correct for s in out_of_scope)}/{len(out_of_scope)}")

    steps = [round(x / 20, 2) for x in range(0, 21)]
    best_weights, best_band = grounding.WEIGHTS, -1.0
    for g, c, s in itertools.product(steps, repeat=3):
        if abs(g + c + s - 1.0) > 1e-6 or s > 0.6:
            # Capping self-report at 0.6 is a guardrail, not a tuning choice: it
            # is the one signal an ungrounded answer can still score highly on,
            # so letting the search hand it a majority would defeat the blend.
            continue
        weights = ConfidenceWeights(grounding=g, citation_coverage=c, self_report=s)
        score = band_score(samples, weights)
        if score > best_band:
            best_weights, best_band = weights, score

    best_threshold, best_thr_score, detail = grounding.MIN_GROUNDING_SCORE, -1.0, (0, 0)
    for threshold in [round(x / 100, 2) for x in range(0, 61)]:
        score, kept, dropped = threshold_score(samples, threshold)
        if score > best_thr_score:
            best_threshold, best_thr_score, detail = threshold, score, (kept, dropped)

    print("\nbest configuration")
    print(f"  grounding        {best_weights.grounding}")
    print(f"  citation_coverage{best_weights.citation_coverage:>6}")
    print(f"  self_report      {best_weights.self_report}")
    current_band = band_score(samples, grounding.WEIGHTS)
    print(f"  band accuracy    {best_band:.0%}  (current: {current_band:.0%})")
    print(f"  MIN_GROUNDING    {best_threshold}  (current: {grounding.MIN_GROUNDING_SCORE})")
    print(f"    would keep {detail[0]} out-of-scope above the floor, drop {detail[1]} good answers")

    if write_back:
        _write_back(best_weights, best_threshold)
        print("\nwrote the new values into app/agent/grounding.py")
    else:
        print("\nre-run with --write to apply these to app/agent/grounding.py")
    return 0


def _write_back(weights: ConfidenceWeights, threshold: float) -> None:
    path = Path(__file__).parent.parent / "app" / "agent" / "grounding.py"
    text = path.read_text(encoding="utf-8")
    text = text.replace(
        f"    grounding: float = {ConfidenceWeights().grounding}",
        f"    grounding: float = {weights.grounding}",
    )
    text = text.replace(
        f"MIN_GROUNDING_SCORE = {grounding.MIN_GROUNDING_SCORE}",
        f"MIN_GROUNDING_SCORE = {threshold}",
    )
    path.write_text(text, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["collect", "search"])
    parser.add_argument(
        "--write", action="store_true", help="apply the best configuration to grounding.py"
    )
    args = parser.parse_args()

    if args.command == "collect":
        return asyncio.run(collect())
    return search(args.write)


if __name__ == "__main__":
    sys.exit(main())
