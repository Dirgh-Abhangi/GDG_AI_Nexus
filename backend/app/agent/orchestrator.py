"""The turn pipeline.

    ingest -> understand -> (pending? action? ambiguous?) -> retrieve -> answer
           -> verify -> persist

Three ways a turn can be handled, checked in this order:

1. **A pending collection** -- the user is mid-registration or mid-clarification,
   so their message answers whatever we last asked. This is checked *first*,
   before intent classification, because "yes" or "2nd year" classifies as
   nothing on its own; its meaning comes entirely from the question it answers.
2. **An action intent** -- hand off to the slot machine.
3. **An information request** -- retrieve, and either ask which of several things
   they meant or answer with the grounding gate applied.

Verification is the step that matters. The model's reply is a *proposal*,
accepted only once its citations resolve to chunks that were really retrieved.
"""

from __future__ import annotations

import logging
import re
import time
import uuid
from collections.abc import Sequence

from sqlalchemy import select

from app.agent import answer as answer_pass
from app.agent import clarify, facts, grounding
from app.agent.actions import machine, registry
from app.agent.actions.types import Action, ActionTurn
from app.agent.schemas import (
    ActionField,
    ConfidenceBand,
    Intent,
    RefusalReason,
    TurnResult,
    UnderstandResult,
)
from app.agent.understand import understand as understand_pass
from app.config import get_settings
from app.db.models import Message as MessageRow
from app.db.models import Session as SessionRow
from app.db.models import UnansweredQuery
from app.db.session import session_scope
from app.kb.retriever import RetrievalResult, Retriever, get_retriever
from app.llm.client import LLMClient, get_client

logger = logging.getLogger(__name__)

#: How much more context a "list everything" question gets. Enough to cover a
#: whole family of facts, capped so a bulk question cannot blow the token budget.
BULK_RETRIEVAL_MULTIPLIER = 4

SMALLTALK_REPLY = (
    "Hi! I'm the GDG On Campus assistant. Ask me about our teams, events, "
    "recruitment, or club rules, or tell me to register you for something."
)


def ensure_session(session_id: str | None) -> str:
    """Return an existing session ID, or create one.

    An unknown ID creates a session under that ID rather than rejecting it, so a
    client holding a stale ID keeps working instead of losing its conversation.
    """
    resolved = session_id or uuid.uuid4().hex
    with session_scope() as session:
        if session.get(SessionRow, resolved) is None:
            session.add(SessionRow(id=resolved))
    return resolved


def load_history(session_id: str, limit: int | None = None) -> list[dict[str, str]]:
    limit = limit or get_settings().history_turns * 2
    with session_scope() as session:
        rows = session.scalars(
            select(MessageRow)
            .where(MessageRow.session_id == session_id)
            .order_by(MessageRow.id.desc())
            .limit(limit)
        ).all()
    return [{"role": row.role, "content": row.content} for row in reversed(rows)]


def _record_user_message(session_id: str, content: str) -> None:
    with session_scope() as session:
        session.add(MessageRow(session_id=session_id, role="user", content=content))


def _record_assistant_message(session_id: str, result: TurnResult) -> int | None:
    with session_scope() as session:
        row = MessageRow(
            session_id=session_id,
            role="assistant",
            content=result.answer,
            intent=str(result.intent),
            standalone_query=result.standalone_query,
            confidence=result.confidence,
            confidence_band=str(result.confidence_band),
            grounding_score=result.grounding_score,
            citations=[citation.chunk_id for citation in result.citations],
            refused=result.refused,
            latency_ms=result.latency_ms,
            prompt_tokens=result.prompt_tokens,
            completion_tokens=result.completion_tokens,
            provider=result.provider,
            pool_entry_id=result.pool_entry_id,
        )
        session.add(row)
        session.flush()
        return row.id


def _record_gap(session_id: str, understood: UnderstandResult, result: TurnResult) -> None:
    """Every refusal becomes a row in the knowledge-base gap list."""
    with session_scope() as session:
        session.add(
            UnansweredQuery(
                session_id=session_id,
                query=understood.standalone_query,
                standalone_query=understood.standalone_query,
                intent=str(understood.intent),
                reason=str(result.refusal_reason or RefusalReason.PIPELINE_ERROR),
                top_score=result.grounding_score,
            )
        )


def _awaiting_for(turn: ActionTurn, action: Action) -> str | None:
    if turn.completed or turn.cancelled:
        return None
    if turn.state == "awaiting_confirmation":
        return "confirmation"
    return "clarification" if action.is_clarification else "slot"


def _action_result(
    session_id: str, intent: Intent, query: str, turn: ActionTurn, action: Action
) -> TurnResult:
    """An action turn makes no factual claim, so the grounding gate does not apply.

    Its truthfulness comes from the database write it describes, not from
    retrieved text -- confidence is therefore reported as certain rather than
    borrowed from a similarity score that means nothing here.
    """
    return TurnResult(
        session_id=session_id,
        answer=turn.reply,
        intent=intent,
        standalone_query=query,
        confidence=1.0,
        confidence_band=ConfidenceBand.HIGH,
        grounding_score=0.0,
        refused=False,
        action_name=turn.action_name,
        action_title=action.title,
        action_state=turn.state,
        action_fields=_form_fields(turn, action),
        action_result_ref=turn.result_ref,
        awaiting=_awaiting_for(turn, action),
        options=turn.options,
    )


def _form_fields(turn: ActionTurn, action: Action) -> list[ActionField]:
    """Render the action's slots as a form snapshot for this turn.

    Clarifications are excluded: a "which one did you mean?" prompt is a
    question, not a form, and drawing a one-row form around it would be noise.
    """
    if action.is_clarification:
        return []
    return [
        ActionField(
            name=slot.name,
            label=slot.label or slot.name.replace("_", " ").title(),
            value=turn.display.get(slot.name)
            or (str(turn.filled[slot.name]) if slot.name in turn.filled else None),
            filled=slot.name in turn.filled,
            required=not slot.optional,
            active=turn.asked == slot.name,
            options=slot.option_list(),
        )
        for slot in action.slots
    ]


#: "I want to join the club" and "sign me up for HackFest" share most of their
#: vocabulary, and the classifier confuses them. Joining is a question about the
#: recruitment process; registering needs a specific event.
_WANTS_TO_JOIN = re.compile(
    r"\b(join|joining|become a member|be a part of|get in(?:to)?|sign up for)\b"
    r"[^.?!]{0,40}\b(club|gdg|community|team|chapter)\b",
    re.IGNORECASE,
)


def misrouted_to_registration(action: Action, message: str, retriever) -> bool:
    """True when a registration flow is about to start with no event in sight.

    Starting one anyway is the worst outcome available: the machine asks for an
    event the user never mentioned, then rejects whatever it extracts, and the
    person who asked how to join the club is told their name is not a valid
    event. Answering the question they asked is strictly better.
    """
    if action.name != registry.REGISTER.name:
        return False
    if not _WANTS_TO_JOIN.search(message or ""):
        return False

    # If they did name a real event, honour the registration after all.
    store = getattr(retriever, "store", None)
    if store is not None:
        for chunk_ids in store.gazetteer.matches(message).values():
            if any(chunk_id.startswith("event.") for chunk_id in chunk_ids):
                return False
    return True


def _rebuild_action(action_name: str, payload: dict) -> Action | None:
    if action_name == clarify.CLARIFY_ACTION:
        return clarify.action_from_meta(payload.get("meta") or {})
    return registry.get(action_name)


async def handle_turn(
    session_id: str | None,
    message: str,
    *,
    client: LLMClient | None = None,
    retriever: Retriever | None = None,
) -> TurnResult:
    started = time.perf_counter()
    client = client or get_client()
    retriever = retriever or get_retriever()

    resolved = ensure_session(session_id)
    _record_user_message(resolved, message)
    history = load_history(resolved)[:-1]  # exclude the message just stored

    result = await _route(resolved, message, history, client, retriever)
    result.latency_ms = int((time.perf_counter() - started) * 1000)
    result.message_id = _record_assistant_message(resolved, result)
    return result


async def _route(
    session_id: str,
    message: str,
    history: Sequence[dict[str, str]],
    client: LLMClient,
    retriever: Retriever,
) -> TurnResult:
    # 1. Mid-collection. Checked before classification because a bare "yes" or
    #    "2nd year" only means something relative to the outstanding question.
    pending = machine.load_pending(session_id)
    if pending:
        action_name, payload, _ = pending
        action = _rebuild_action(action_name, payload)
        if action is not None:
            turn = await machine.step(session_id, action, message, client=client)
            if turn.resume_query:
                # Either a clarification resolved, or a question asked mid-form.
                # Both want the same thing next: a grounded answer.
                understood = UnderstandResult(
                    intent=Intent.FAQ_CLUB, standalone_query=turn.resume_query
                )
                if turn.deferred:
                    # The form is still open, so history resolves the pronoun in
                    # "when is it?" -- worth the extra pass, because the question
                    # arrives mid-conversation and is rarely self-contained.
                    understood = await understand_pass(client, message, history)
                answered = await _information_turn(
                    session_id, understood, client, retriever, allow_clarification=False
                )
                if turn.deferred:
                    return _resumed_form(session_id, answered, turn, action)
                return answered
            intent = _intent_for_action(action_name)
            return _action_result(session_id, intent, message, turn, action)
        logger.warning("dropping unresolvable pending action %r", action_name)

    # 2. Classify.
    understood = await understand_pass(client, message, history)
    if understood.user_facts:
        facts.set_facts(session_id, understood.user_facts, source="volunteered")

    if understood.intent is Intent.SMALLTALK:
        return TurnResult(
            session_id=session_id,
            answer=SMALLTALK_REPLY,
            intent=understood.intent,
            standalone_query=understood.standalone_query,
            confidence=1.0,
            confidence_band=ConfidenceBand.HIGH,
            grounding_score=0.0,
        )

    # 3. Action intents hand off to the slot machine.
    action = registry.for_intent(understood.intent)
    if action is not None and misrouted_to_registration(action, message, retriever):
        logger.info("re-routing a club-joining question away from event registration")
        understood.intent = Intent.FAQ_RECRUITMENT
        action = None

    if action is not None:
        turn = await machine.step(session_id, action, message, client=client)
        if turn.resume_query:  # pragma: no cover - real actions do not resume
            understood.standalone_query = turn.resume_query
        else:
            return _action_result(
                session_id, understood.intent, understood.standalone_query, turn, action
            )

    return await _information_turn(session_id, understood, client, retriever)


def _resumed_form(
    session_id: str, answered: TurnResult, turn: ActionTurn, action: Action
) -> TurnResult:
    """Fold the still-open form back onto an answer given mid-registration.

    The grounded answer keeps its own citations and confidence -- it really was
    a retrieval turn -- and the outstanding prompt is appended so the user is not
    left wondering whether the form survived. It did: nothing about the pending
    row was touched.
    """
    if turn.reply:
        answered.answer = f"{answered.answer}\n\n{turn.reply}"
    answered.action_name = action.name
    answered.action_title = action.title
    answered.action_state = turn.state
    answered.action_fields = _form_fields(turn, action)
    answered.awaiting = _awaiting_for(turn, action)
    answered.options = list(turn.options)
    return answered


def _intent_for_action(action_name: str) -> Intent:
    for intent, name in registry.INTENT_ACTIONS.items():
        if name == action_name:
            return intent
    return Intent.FAQ_CLUB


async def _information_turn(
    session_id: str,
    understood: UnderstandResult,
    client: LLMClient,
    retriever: Retriever,
    *,
    allow_clarification: bool = True,
) -> TurnResult:
    # A question asking for the whole set needs the whole set retrieved. At the
    # default top_k a "list every team with its contact" question returns three
    # of six, and the model fills the gaps from whatever else is in context --
    # producing an answer that looks complete and is quietly wrong.
    top_k = None
    if clarify.asks_for_everything(understood.standalone_query):
        top_k = get_settings().retrieval_top_k * BULK_RETRIEVAL_MULTIPLIER

    retrieval = await retriever.retrieve(understood.standalone_query, top_k=top_k)

    if allow_clarification:
        ambiguity = _detect(understood, retrieval, getattr(retriever, "store", None))
        if ambiguity is not None:
            action = clarify.action_for(ambiguity)
            turn = await machine.step(
                session_id,
                action,
                understood.standalone_query,
                client=client,
                meta=ambiguity.as_meta(),
            )
            if not turn.resume_query:
                return _action_result(
                    session_id, understood.intent, understood.standalone_query, turn, action
                )
            # The original message already named the choice, so no question was
            # needed after all -- answer the refined question directly.
            understood.standalone_query = turn.resume_query
            retrieval = await retriever.retrieve(understood.standalone_query, top_k=top_k)

    proposal = None
    telemetry: dict = {}
    # Nothing retrieved means nothing to ground an answer in. Skipping the second
    # model call is both cheaper and strictly more reliable than asking a model
    # to decline.
    if retrieval.chunks:
        # Everything the user has told us about themselves this session, so
        # the answer can be about them rather than about the club in general.
        proposal, telemetry = await answer_pass.answer(
            client,
            understood.standalone_query,
            retrieval,
            facts.get_facts(session_id),
        )

    return _finalize(session_id, understood, retrieval, proposal, telemetry)


def _detect(understood: UnderstandResult, retrieval: RetrievalResult, store=None):
    """Code first, then the model's own suspicion as a backstop."""
    gazetteer = store.gazetteer if store is not None else None
    ambiguity = clarify.detect_ambiguity(understood.standalone_query, retrieval, gazetteer)
    if ambiguity is not None:
        return ambiguity
    if understood.needs_clarification and understood.clarification_question:
        return clarify.Ambiguity(
            family="unknown",
            term="",
            question=understood.clarification_question,
            options=[],
            original_query=understood.standalone_query,
        )
    return None


def _finalize(
    session_id: str,
    understood: UnderstandResult,
    retrieval: RetrievalResult,
    proposal,
    telemetry: dict,
) -> TurnResult:
    cited: Sequence[str] = proposal.citations if proposal else []
    valid, invalid = grounding.validate_citations(cited, retrieval)
    refusal = grounding.apply_refusal_gate(proposal, retrieval, valid)

    coverage = grounding.citation_coverage(valid, invalid)
    confidence = grounding.compute_confidence(
        grounding_score=retrieval.grounding_score,
        coverage=coverage,
        self_confidence=proposal.self_confidence if proposal else 0.0,
    )

    common = {
        "session_id": session_id,
        "intent": understood.intent,
        "standalone_query": understood.standalone_query,
        "grounding_score": retrieval.grounding_score,
        "invalid_citations": invalid,
        "dense_used": retrieval.dense_used,
        "degraded_reason": retrieval.degraded_reason,
        "prompt_tokens": telemetry.get("prompt_tokens", 0),
        "completion_tokens": telemetry.get("completion_tokens", 0),
        "provider": telemetry.get("provider"),
        "pool_entry_id": telemetry.get("pool_entry_id"),
    }

    if refusal is not None:
        if invalid:
            logger.warning("refusing turn (%s); model cited unknown chunks: %s", refusal, invalid)
        result = TurnResult(
            answer=grounding.REFUSAL_TEMPLATE,
            confidence=0.0,
            confidence_band=ConfidenceBand.LOW,
            citations=[],
            refused=True,
            refusal_reason=refusal,
            **common,
        )
        # Only content refusals belong in the gap list. A pipeline error means the
        # model never answered, so filing it would invent a knowledge-base hole
        # that does not exist and skew the dashboard's gap report.
        if refusal is not RefusalReason.PIPELINE_ERROR:
            _record_gap(session_id, understood, result)
        return result

    band = grounding.band_for(confidence)
    text = proposal.answer.strip()
    if band is ConfidenceBand.LOW:
        # Grounded but shaky. Say so in the reply rather than relying on the user
        # noticing a colour on a chip.
        text = f"{text}{grounding.LOW_CONFIDENCE_SUFFIX}"

    return TurnResult(
        answer=text,
        confidence=confidence,
        confidence_band=band,
        citations=grounding.build_citations(valid, retrieval),
        refused=False,
        **common,
    )
