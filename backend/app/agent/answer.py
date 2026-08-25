"""Pass 2: answer strictly from the retrieved context.

Runs on each pool entry's large model. Not token-streamed, deliberately: citation
validation cannot run on a half-emitted answer, and streaming a sentence that the
grounding gate then withdraws would be worse than a short wait. Groq returns a
few hundred tokens per second, so the UI types the finished text instead.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping

from app.agent.persona import DEFAULT_PERSONA, Persona
from app.agent.prompts import load
from app.agent.schemas import AnswerResult
from app.kb.retriever import RetrievalResult
from app.llm.client import LLMClient
from app.llm.types import AllProvidersExhausted, EmptyPoolError, LLMError

logger = logging.getLogger(__name__)

Message = dict[str, str]


def render_context(retrieval: RetrievalResult) -> str:
    """Format chunks as ``[C1] (chunk.id) text``.

    Both the positional label and the real chunk ID are shown because models cite
    in whichever form they were given; showing both means either is resolvable,
    and the grounding gate accepts either.
    """
    lines = []
    for position, chunk in enumerate(retrieval.chunks, start=1):
        lines.append(f"[C{position}] ({chunk.id}) {chunk.text}")
    return "\n".join(lines)


#: How a remembered fact is described to the model. Keys the user never gave are
#: simply absent, so the prompt never implies knowledge we do not have.
_FACT_LABELS = {
    "full_name": "their name is {}",
    "year": "they are in year {} of study",
    "team_interest": "they are interested in {}",
    "email": "their email is {}",
    "phone": "their phone number is {}",
}


def render_facts(facts: Mapping[str, str] | None) -> str:
    """Describe what the user has told us about themselves.

    These are extracted by the understand pass at no extra cost and were, until
    now, stored and never used. Without them the assistant cannot tell a 2nd year
    asking about eligibility that they *are* eligible; it can only recite the
    rule and leave them to apply it.
    """
    if not facts:
        return ""
    described = [
        _FACT_LABELS[key].format(value)
        for key, value in facts.items()
        if key in _FACT_LABELS and value
    ]
    if not described:
        return ""
    return (
        "About the person asking (they told you this earlier in the "
        f"conversation): {', '.join(described)}.\n\n"
    )


def system_prompt(persona: Persona = DEFAULT_PERSONA) -> str:
    """The behavioural contract with this deployment's identity slotted in.

    The contract is domain-agnostic on purpose: reusing this engine elsewhere
    means swapping the persona, not editing the rules that make answers
    trustworthy.
    """
    return load("answer").replace("{persona}", persona.render())


def build_messages(
    query: str,
    retrieval: RetrievalResult,
    facts: Mapping[str, str] | None = None,
    persona: Persona = DEFAULT_PERSONA,
) -> list[Message]:
    return [
        {"role": "system", "content": system_prompt(persona)},
        {
            "role": "user",
            "content": (
                f"Context:\n{render_context(retrieval)}\n\n"
                f"{render_facts(facts)}"
                f"Question:\n{query}\n\n"
                "Return the JSON object."
            ),
        },
    ]


async def answer(
    client: LLMClient,
    query: str,
    retrieval: RetrievalResult,
    facts: Mapping[str, str] | None = None,
) -> tuple[AnswerResult | None, dict]:
    """Return the parsed answer plus call telemetry.

    ``None`` for *content* failures -- a malformed response the repair loop could
    not fix -- because the refusal gate already owns that decision.

    Infrastructure failures deliberately propagate instead. If there are no
    credentials, or every provider is rate-limited, telling the user "I don't
    have that in the club information" would blame the knowledge base for an
    outage and quietly file a fake gap in the dashboard. The API turns these into
    a 503 that says what is actually wrong.
    """
    telemetry: dict = {}
    try:
        structured = await client.complete_json(
            build_messages(query, retrieval, facts),
            AnswerResult,
            temperature=0.1,
            max_tokens=800,
        )
    except (EmptyPoolError, AllProvidersExhausted):
        raise
    except LLMError as exc:
        logger.warning("answer pass failed: %s", exc)
        return None, telemetry

    response = structured.response
    telemetry = {
        "latency_ms": response.latency_ms,
        "prompt_tokens": response.usage.prompt_tokens,
        "completion_tokens": response.usage.completion_tokens,
        "provider": response.provider,
        "pool_entry_id": response.entry_id,
        "repairs": structured.repairs,
    }
    return structured.data, telemetry
