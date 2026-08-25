"""Pass 1: classify intent and rewrite the message to stand alone.

Runs on each pool entry's *fast* model. It is cheap, so it can afford to run on
every turn, and its single most valuable output is ``standalone_query``:
retrieval never sees the conversation, so "Who leads it?" has to become "Who
leads the AIML team?" before it is searched. Without this step multi-turn memory
does not work at all -- the dense and lexical legs both receive a query with no
content in it.

A model *quirk* must never take a turn down: unparseable output falls back to a
keyword heuristic and the user still gets an answer, just from a less precise
query. An *outage* is different and propagates, because continuing without
credentials only produces a refusal further down the pipeline that blames the
knowledge base for a configuration problem.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Sequence

from app.agent.prompts import load
from app.agent.schemas import Intent, UnderstandResult
from app.config import get_settings
from app.llm.client import LLMClient
from app.llm.types import AllProvidersExhausted, EmptyPoolError, LLMError

logger = logging.getLogger(__name__)

Message = dict[str, str]

#: Cheap keyword hints, used only when the model call fails. Deliberately crude:
#: its job is to be better than a fixed guess, not to replace the model.
#: Ordered: action intents win over topic intents, because a message that both
#: asks and requests ("when is HackFest, sign me up") is an action.
#: Only the *leading* word boundary is anchored. A trailing \b would make
#: "rules" miss a "rule" pattern and "teams" miss "team", which is precisely the
#: phrasing users reach for.
_HINT_PATTERNS: tuple[tuple[Intent, str], ...] = (
    (Intent.ACTION_REGISTER, r"\b(register|sign\s*me|sign\s*up|enroll|book)"),
    (Intent.ACTION_FEEDBACK, r"\b(feedback|complain|suggest)"),
    (Intent.ACTION_STATUS, r"\b(am i registered|my registration|status of)"),
    (Intent.FAQ_RECRUITMENT, r"\b(join|recruit|apply|applic|eligib)"),
    (Intent.FAQ_RULES, r"\b(rule|alumni|switch|contribut|stay active)"),
    (Intent.FAQ_CONTACT, r"\b(contact|email|president|vice president|tech head|reach)"),
    (Intent.FAQ_EVENT, r"\b(event|workshop|hackfest|bootcamp|study jam|ctf|when is)"),
    (Intent.FAQ_TEAM, r"\b(team|lead|aiml|web\s*dev|app\s*dev|cloud|cyber|design)"),
)

_FALLBACK_HINTS: tuple[tuple[Intent, re.Pattern[str]], ...] = tuple(
    (intent, re.compile(pattern, re.IGNORECASE)) for intent, pattern in _HINT_PATTERNS
)


def fallback_result(message: str) -> UnderstandResult:
    """Best-effort classification with no model involved."""
    for intent, pattern in _FALLBACK_HINTS:
        if pattern.search(message):
            return UnderstandResult(intent=intent, standalone_query=message, entities=[])
    return UnderstandResult(intent=Intent.FAQ_CLUB, standalone_query=message, entities=[])


def build_messages(message: str, history: Sequence[Message]) -> list[Message]:
    turns = list(history)[-get_settings().history_turns :]
    transcript = (
        "\n".join(f"{turn['role']}: {turn['content']}" for turn in turns)
        if turns
        else "(this is the first message in the conversation)"
    )
    return [
        {"role": "system", "content": load("understand")},
        {
            "role": "user",
            "content": (
                f"Conversation so far:\n{transcript}\n\n"
                f"Latest user message:\n{message}\n\n"
                "Return the JSON object."
            ),
        },
    ]


async def understand(
    client: LLMClient,
    message: str,
    history: Sequence[Message] = (),
) -> UnderstandResult:
    try:
        structured = await client.complete_json(
            build_messages(message, history),
            UnderstandResult,
            fast=True,
            temperature=0.0,
            max_tokens=400,
        )
    except (EmptyPoolError, AllProvidersExhausted):
        # Not a model quirk but an outage or a missing key. Falling back to
        # heuristics here would let the turn continue and then fail further
        # down as a knowledge gap, hiding the real cause.
        raise
    except LLMError as exc:
        logger.warning("understand pass failed, using heuristic fallback: %s", exc)
        return fallback_result(message)

    result = structured.data
    # A model that returns an empty or evasive rewrite would blank out retrieval,
    # so fall back to the raw message rather than searching for nothing.
    if len(result.standalone_query.strip()) < 2:
        result.standalone_query = message
    return result
