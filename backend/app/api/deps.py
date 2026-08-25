"""Shared FastAPI dependencies.

The LLM client and retriever are injected rather than imported at call sites so
tests can swap in deterministic stubs through ``app.dependency_overrides`` and
still exercise the real routing, validation and persistence.
"""

from __future__ import annotations

from app.kb.retriever import Retriever, get_retriever
from app.llm.client import LLMClient, get_client


def llm_client() -> LLMClient:
    return get_client()


def retriever() -> Retriever:
    return get_retriever()
