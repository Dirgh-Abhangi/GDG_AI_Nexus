"""Live smoke test for the pool: ``python -m app.llm.smoke``.

Deliberately not a pytest test. It needs real credentials and real network, and
its job is to answer "are my keys actually working right now?" before a demo.
"""

from __future__ import annotations

import asyncio
import logging
import sys

from pydantic import BaseModel, Field

from app.config import get_settings
from app.llm.client import LLMClient
from app.llm.pool import KeyPool
from app.llm.types import AllProvidersExhausted, EmptyPoolError, LLMError


class Ping(BaseModel):
    club: str = Field(description="the club name mentioned in the question")
    confident: bool


async def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    settings = get_settings()
    entries = settings.enabled_pool_entries()

    if not entries:
        print("No credentials in LLM_POOL. Add at least one entry to backend/.env:")
        print('  LLM_POOL=\'[{"provider":"groq","api_key":"gsk_..."}]\'')
        return 1

    print(f"pool: {len(entries)} entr{'y' if len(entries) == 1 else 'ies'}")
    for entry in entries:
        print(
            f"  {entry.entry_id:32} {entry.resolved_model()}  (fast: {entry.resolved_fast_model()})"
        )

    accounts = {(e.provider, e.account_label) for e in entries}
    if len(accounts) < len(entries):
        print(
            "\nNOTE: some entries share a provider+account. Groq rate-limits per\n"
            "      organization, so those entries share one bucket and do not add\n"
            "      throughput. Use separate accounts or providers for real headroom."
        )

    async with LLMClient(KeyPool(entries)) as client:
        print("\n[1/3] plain completion")
        try:
            reply = await client.complete(
                [{"role": "user", "content": "Reply with exactly: pong"}],
                max_tokens=256,
            )
        except (AllProvidersExhausted, EmptyPoolError, LLMError) as exc:
            print(f"  FAILED: {exc}")
            return 1
        print(f"  {reply.content.strip()!r} via {reply.entry_id} ({reply.latency_ms}ms)")
        print(f"  model={reply.model} tokens={reply.usage.total_tokens}")

        print("\n[2/3] structured output")
        try:
            structured = await client.complete_json(
                [
                    {
                        "role": "user",
                        "content": "Which club does 'GDG On Campus runs workshops' refer to?",
                    }
                ],
                Ping,
            )
        except LLMError as exc:
            print(f"  FAILED: {exc}")
            return 1
        print(f"  {structured.data!r} (repairs: {structured.repairs})")

        print("\n[3/3] fast model")
        try:
            fast = await client.complete(
                [{"role": "user", "content": "Reply with exactly: ok"}],
                fast=True,
                max_tokens=256,
            )
        except LLMError as exc:
            print(f"  FAILED: {exc}")
            return 1
        print(f"  {fast.content.strip()!r} via {fast.model} ({fast.latency_ms}ms)")

        print("\npool health")
        for health in client.pool.health():
            print(
                f"  {health.entry_id:32} {health.status:8} "
                f"ok={health.success_count} 429={health.rate_limit_count} "
                f"err={health.error_count} tokens={health.prompt_tokens + health.completion_tokens}"
            )

    print("\nall checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
