"""Interactive console for the turn pipeline: ``python -m app.agent.repl``.

Exists so the pipeline can be exercised end to end before there is any HTTP layer
or UI, and so a demo can be rehearsed without a browser. Needs real credentials
in ``LLM_POOL``.
"""

from __future__ import annotations

import asyncio
import logging
import sys

from app.agent.orchestrator import handle_turn
from app.agent.schemas import ConfidenceBand, TurnResult
from app.config import get_settings
from app.kb.retriever import get_chunk_store
from app.llm.client import LLMClient, get_client

BANDS = {
    ConfidenceBand.HIGH: "HIGH  ",
    ConfidenceBand.MEDIUM: "MEDIUM",
    ConfidenceBand.LOW: "LOW   ",
}


def render(result: TurnResult) -> str:
    lines = ["", result.answer, ""]
    meta = (
        f"  intent={result.intent}  confidence={result.confidence:.2f} "
        f"[{BANDS[result.confidence_band].strip()}]  grounding={result.grounding_score:.2f}"
    )
    lines.append(meta)
    if result.refused:
        lines.append(f"  REFUSED: {result.refusal_reason}")
    if result.citations:
        lines.append("  sources:")
        for citation in result.citations:
            lines.append(f"    - {citation.chunk_id}  ({citation.source_label})")
    if result.invalid_citations:
        lines.append(f"  fabricated citations dropped: {result.invalid_citations}")
    if result.degraded_reason:
        lines.append(f"  note: {result.degraded_reason}")
    lines.append(
        f"  {result.latency_ms}ms  tokens={result.prompt_tokens}+{result.completion_tokens}"
        f"  via={result.pool_entry_id or 'n/a'}"
    )
    if result.standalone_query.strip().lower() != "":
        lines.append(f"  rewritten: {result.standalone_query!r}")
    return "\n".join(lines)


async def main() -> int:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    settings = get_settings()

    if not settings.enabled_pool_entries():
        print("No credentials in LLM_POOL. Add at least one entry to backend/.env:")
        print('  LLM_POOL=\'[{"provider":"groq","api_key":"gsk_..."}]\'')
        return 1

    store = get_chunk_store()
    store.refresh()
    print(f"knowledge base: {len(store.rows)} chunks, {store.gazetteer.size} aliases")
    print("type a question, or 'quit' to leave. Ctrl-C also works.\n")

    client: LLMClient = get_client()
    session_id: str | None = None
    try:
        while True:
            try:
                message = input("you> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                return 0
            if not message:
                continue
            if message.lower() in {"quit", "exit", ":q"}:
                return 0

            result = await handle_turn(session_id, message, client=client)
            session_id = result.session_id
            print(render(result))
            print()
    finally:
        await client.aclose()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
