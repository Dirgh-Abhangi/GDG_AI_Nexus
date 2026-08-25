"""Typed results passed between the stages of a turn.

``UnderstandResult`` and ``AnswerResult`` are what the two LLM calls must produce;
they double as the validation contract the client repairs against. ``TurnResult``
is what the API and the dashboard consume.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field, field_validator


class Intent(StrEnum):
    FAQ_CLUB = "faq_club"
    FAQ_TEAM = "faq_team"
    FAQ_EVENT = "faq_event"
    FAQ_RECRUITMENT = "faq_recruitment"
    FAQ_RULES = "faq_rules"
    FAQ_CONTACT = "faq_contact"
    ACTION_REGISTER = "action_register"
    ACTION_FEEDBACK = "action_feedback"
    ACTION_STATUS = "action_status"
    SMALLTALK = "smalltalk"
    OUT_OF_SCOPE = "out_of_scope"

    @property
    def is_action(self) -> bool:
        return self.startswith("action_")

    @property
    def is_faq(self) -> bool:
        return self.startswith("faq_")


class ConfidenceBand(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class RefusalReason(StrEnum):
    """Why an answer was withheld. Recorded so the dashboard can distinguish
    'the knowledge base has a gap' from 'the model misbehaved'."""

    NO_RETRIEVAL = "no_retrieval"
    MODEL_DECLINED = "model_declined"
    NO_VALID_CITATIONS = "no_valid_citations"
    WEAK_GROUNDING = "weak_grounding"
    PIPELINE_ERROR = "pipeline_error"


class UnderstandResult(BaseModel):
    """Output of the cheap first pass."""

    intent: Intent = Intent.FAQ_CLUB
    #: The user's message rewritten to stand alone. "Who leads it?" becomes
    #: "Who leads the AIML team?" -- retrieval sees a complete question instead
    #: of a dangling pronoun, which is what makes multi-turn memory work.
    standalone_query: str
    entities: list[str] = Field(default_factory=list)

    #: The model's own suspicion that the message cannot be resolved -- typically
    #: a pronoun with no antecedent. A backstop for the cases the deterministic
    #: catalogue check in ``clarify.py`` cannot enumerate, never the only gate.
    needs_clarification: bool = False
    clarification_question: str | None = None

    #: Things the user said about themselves in passing ("I'm in 2nd year").
    #: Captured on this call because it costs nothing extra, then reused to
    #: personalise answers and pre-fill action slots.
    user_facts: dict[str, str] = Field(default_factory=dict)

    @field_validator("standalone_query")
    @classmethod
    def _non_empty(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("standalone_query must not be empty")
        return value.strip()


class AnswerResult(BaseModel):
    """Output of the grounded answer pass."""

    answer: str = ""
    #: Chunk IDs the answer relies on. Validated against what was actually
    #: retrieved; anything else is a fabricated reference.
    citations: list[str] = Field(default_factory=list)
    self_confidence: float = 0.5
    #: The model's own claim that the context was sufficient. One input to the
    #: refusal gate, never the whole of it.
    answered: bool = True

    @field_validator("self_confidence")
    @classmethod
    def _clamp(cls, value: float) -> float:
        return max(0.0, min(1.0, float(value)))


class Citation(BaseModel):
    chunk_id: str
    source_label: str
    text: str


class ActionField(BaseModel):
    """One row of the form the user watches fill in.

    The assistant collects these conversationally, so showing the form as it
    fills is the difference between "the bot asked me four questions" and
    "I can see exactly what it is about to submit on my behalf".
    """

    name: str
    label: str
    value: str | None = None
    filled: bool = False
    required: bool = True
    #: True for the field being asked right now, so the UI can highlight it.
    active: bool = False
    #: Fixed choices, where the field has them.
    options: list[str] = Field(default_factory=list)


class TurnResult(BaseModel):
    session_id: str
    message_id: int | None = None
    answer: str
    intent: Intent
    standalone_query: str

    confidence: float
    confidence_band: ConfidenceBand
    grounding_score: float
    citations: list[Citation] = Field(default_factory=list)

    refused: bool = False
    refusal_reason: RefusalReason | None = None
    #: Citation IDs the model produced that were not in the retrieved set. Kept
    #: for the dashboard: a rising count is an early warning of prompt drift.
    invalid_citations: list[str] = Field(default_factory=list)

    # --- action / clarification state -----------------------------------
    #: Set when this turn was handled by the slot machine rather than by RAG.
    action_name: str | None = None
    action_title: str | None = None
    action_state: str | None = None
    #: The live form. Empty on ordinary question turns.
    action_fields: list[ActionField] = Field(default_factory=list)
    #: Set once the action has run, e.g. the registration reference.
    action_result_ref: str | None = None
    #: What the assistant is waiting on: "slot", "confirmation" or
    #: "clarification". None means the turn is self-contained.
    awaiting: str | None = None
    #: Choices to render as buttons, so the user need not retype an exact name.
    options: list[str] = Field(default_factory=list)

    dense_used: bool = False
    degraded_reason: str | None = None
    latency_ms: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    provider: str | None = None
    pool_entry_id: str | None = None
