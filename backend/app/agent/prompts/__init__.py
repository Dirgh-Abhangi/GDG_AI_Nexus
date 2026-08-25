"""Prompt loading.

Prompts live as ``.md`` files rather than Python string literals so they can be
read, diffed and edited without touching code -- M7 tunes them against the golden
set, and a prompt change should show up in review as a prose diff.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

PROMPT_DIR = Path(__file__).resolve().parent


@lru_cache
def load(name: str) -> str:
    """Return the text of ``<name>.md``. Cached -- prompts do not change at runtime."""
    path = PROMPT_DIR / f"{name}.md"
    if not path.exists():
        raise FileNotFoundError(f"prompt {name!r} not found at {path}")
    return path.read_text(encoding="utf-8").strip()
