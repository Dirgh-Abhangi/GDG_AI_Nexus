"""Database-backed pool health.

Kept out of ``pool.py`` so the pool's state machine carries no database import
and its tests need no database. On Vercel each invocation may be a cold process,
so without this a key that was rate-limited a second ago would look healthy again
and the very next request would burn a rotation rediscovering that.
"""

from __future__ import annotations

from app.db.models import LLMKeyHealth
from app.db.session import session_scope
from app.llm.types import PoolEntry


class DbHealthStore:
    """Mirrors pool health into the ``llm_key_health`` table."""

    def load(self) -> dict[str, dict]:
        with session_scope() as session:
            rows = session.query(LLMKeyHealth).all()
            return {
                row.entry_id: {
                    "status": row.status,
                    "cooldown_until": row.cooldown_until,
                    "last_used_at": row.last_used_at,
                    "success_count": row.success_count,
                    "error_count": row.error_count,
                    "rate_limit_count": row.rate_limit_count,
                    "prompt_tokens": row.prompt_tokens,
                    "completion_tokens": row.completion_tokens,
                    "last_error": row.last_error,
                }
                for row in rows
            }

    def save(self, entry: PoolEntry) -> None:
        with session_scope() as session:
            row = session.get(LLMKeyHealth, entry.entry_id)
            if row is None:
                row = LLMKeyHealth(entry_id=entry.entry_id)
                session.add(row)
            row.provider = entry.provider
            row.account_label = entry.account_label
            row.status = str(entry.status)
            row.cooldown_until = entry.cooldown_until
            row.last_used_at = entry.last_used_at
            row.success_count = entry.success_count
            row.error_count = entry.error_count
            row.rate_limit_count = entry.rate_limit_count
            row.prompt_tokens = entry.prompt_tokens
            row.completion_tokens = entry.completion_tokens
            # Truncated: a provider stack trace in an error body would otherwise
            # bloat every row of the health table.
            row.last_error = (entry.last_error or "")[:500] or None
