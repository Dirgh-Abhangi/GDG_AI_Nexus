"""The anti-fabrication gate.

Everything here is deterministic and runs *after* the model has spoken. That is
the whole point: "never make up an answer" implemented as a prompt instruction is
a request the model may decline, while implemented as a code path it is a
property of the system.

Three independent gates, because each catches what the others miss:

* **Retrieval** -- nothing relevant came back, so there is nothing to ground an
  answer in and we never even ask the model.
* **The model's own ``answered`` flag** -- the model saw the context and says it
  is insufficient. In practice this is the strongest single signal.
* **Citation validation** -- every cited chunk ID must be one we actually
  retrieved. A citation to something else is a fabricated reference, and the
  answer built on it cannot be trusted.

A fourth gate on the retrieval score exists but is deliberately set as a *floor*
rather than a discriminator. With lexical-only retrieval the score does not
separate cleanly -- on this corpus a good question scored 0.24 while an
out-of-scope one about cricket scored 0.44, because it genuinely shared the words
"won" and "2024" with the DevFest fact. Leaning on it would reject good answers
and admit bad ones. It becomes more useful once dense embeddings are enabled,
since cosine separates far better than BM25, and M7 tunes it against the golden
set rather than leaving it guessed.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from app.agent.schemas import (
    AnswerResult,
    Citation,
    ConfidenceBand,
    RefusalReason,
)
from app.kb.retriever import RetrievalResult

_LABEL = re.compile(r"^\[?\s*c(\d+)\s*\]?$", re.IGNORECASE)
_BRACKETS = re.compile(r"^[\[\(\s]+|[\]\)\s.,;]+$")


@dataclass(frozen=True, slots=True)
class ConfidenceWeights:
    """How much each signal contributes. Tuned against the golden set in M7."""

    grounding: float = 0.5
    citation_coverage: float = 0.2
    self_report: float = 0.3

    def total(self) -> float:
        return self.grounding + self.citation_coverage + self.self_report


WEIGHTS = ConfidenceWeights()

#: Floor, not a discriminator -- see the module docstring. Only catches the case
#: where retrieval returned something so weak it is effectively noise.
MIN_GROUNDING_SCORE = 0.12

#: Confidence band boundaries, shown to the user as a High/Medium/Low chip.
BAND_HIGH = 0.70
BAND_MEDIUM = 0.45

REFUSAL_TEMPLATE = (
    "I don't have that in the club information I've been given, so I'd rather not "
    "guess. For anything not covered here, you can reach the team at "
    "info@gdgoncampus.com."
)

LOW_CONFIDENCE_SUFFIX = (
    "\n\nI'm not fully confident about this one. If it matters, please confirm "
    "with info@gdgoncampus.com."
)


def normalize_citation(raw: str, retrieved_ids: Sequence[str]) -> str | None:
    """Map one model-produced citation onto a real chunk ID.

    Models cite in whatever form the prompt showed them, so both the positional
    label (``C2``, ``[C2]``) and the chunk ID itself (``team.aiml``) are accepted.
    Rejecting a correct citation over its formatting would trip the refusal gate
    on a perfectly good answer.
    """
    if not raw:
        return None
    candidate = _BRACKETS.sub("", str(raw).strip())
    if not candidate:
        return None

    label = _LABEL.match(candidate)
    if label:
        index = int(label.group(1)) - 1
        if 0 <= index < len(retrieved_ids):
            return retrieved_ids[index]
        return None

    lowered = candidate.lower()
    for chunk_id in retrieved_ids:
        if chunk_id.lower() == lowered:
            return chunk_id
    return None


def validate_citations(
    cited: Sequence[str], retrieval: RetrievalResult
) -> tuple[list[str], list[str]]:
    """Split model citations into ``(valid_chunk_ids, invalid_raw_strings)``.

    Order is preserved and duplicates collapsed, so a model citing the same chunk
    three times does not inflate its own coverage score.
    """
    retrieved_ids = retrieval.ids
    valid: list[str] = []
    invalid: list[str] = []
    for raw in cited or ():
        resolved = normalize_citation(raw, retrieved_ids)
        if resolved is None:
            invalid.append(str(raw))
        elif resolved not in valid:
            valid.append(resolved)
    return valid, invalid


def citation_coverage(valid: Sequence[str], invalid: Sequence[str]) -> float:
    """Fraction of the model's citations that pointed at real retrieved chunks.

    This measures reference discipline, not answer quality: a model citing three
    chunks where only one exists is drifting, and confidence should fall even if
    the surviving citation happens to support the sentence.
    """
    total = len(valid) + len(invalid)
    if total == 0:
        return 0.0
    return len(valid) / total


def compute_confidence(
    *,
    grounding_score: float,
    coverage: float,
    self_confidence: float,
    weights: ConfidenceWeights = WEIGHTS,
) -> float:
    """Blend the three signals into 0..1.

    Deliberately not the model's self-report alone: models are poorly calibrated
    about their own certainty, and self-report is the only one of the three an
    ungrounded answer can still score highly on.
    """
    raw = (
        weights.grounding * _clamp(grounding_score)
        + weights.citation_coverage * _clamp(coverage)
        + weights.self_report * _clamp(self_confidence)
    )
    divisor = weights.total() or 1.0
    return round(_clamp(raw / divisor), 4)


def band_for(confidence: float) -> ConfidenceBand:
    if confidence >= BAND_HIGH:
        return ConfidenceBand.HIGH
    if confidence >= BAND_MEDIUM:
        return ConfidenceBand.MEDIUM
    return ConfidenceBand.LOW


def apply_refusal_gate(
    answer: AnswerResult | None,
    retrieval: RetrievalResult,
    valid_citations: Sequence[str],
    *,
    min_grounding: float = MIN_GROUNDING_SCORE,
) -> RefusalReason | None:
    """Return the reason to refuse, or ``None`` to let the answer through.

    Ordered most-authoritative first so the recorded reason is the most useful
    explanation of what went wrong, not merely the first condition that tripped.
    """
    if not retrieval.chunks:
        return RefusalReason.NO_RETRIEVAL
    if answer is None:
        return RefusalReason.PIPELINE_ERROR
    if not answer.answered:
        return RefusalReason.MODEL_DECLINED
    if not valid_citations:
        # An unsourced claim is exactly the failure mode this system exists to
        # prevent, however fluent the sentence is.
        return RefusalReason.NO_VALID_CITATIONS
    if retrieval.grounding_score < min_grounding:
        return RefusalReason.WEAK_GROUNDING
    return None


def build_citations(valid: Sequence[str], retrieval: RetrievalResult) -> list[Citation]:
    citations: list[Citation] = []
    for chunk_id in valid:
        chunk = retrieval.by_id(chunk_id)
        if chunk is None:  # pragma: no cover - validate_citations guarantees this
            continue
        citations.append(
            Citation(chunk_id=chunk.id, source_label=chunk.source_label, text=chunk.text)
        )
    return citations


def _clamp(value: float) -> float:
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(1.0, numeric))
