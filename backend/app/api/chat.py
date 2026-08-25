"""Chat endpoint.

Returns the whole ``TurnResult`` rather than just the answer text, because the
interface is meant to show *why* it said what it said -- intent, confidence band,
the chunks it cited, and whether it refused. Hiding that would make the assistant
look more certain than it is.
"""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from app.agent.orchestrator import handle_turn
from app.agent.schemas import TurnResult
from app.api import deps
from app.kb.retriever import Retriever
from app.llm.client import LLMClient
from app.llm.types import AllProvidersExhausted, EmptyPoolError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["chat"])

MAX_MESSAGE_CHARS = 2000


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)
    session_id: str | None = Field(default=None, max_length=64)

    @field_validator("message")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("message must not be blank")
        return text


ClientDep = Annotated[LLMClient, Depends(deps.llm_client)]
RetrieverDep = Annotated[Retriever, Depends(deps.retriever)]


@router.post("/chat", response_model=TurnResult)
async def chat(
    request: ChatRequest,
    client: ClientDep,
    retrieval: RetrieverDep,
) -> TurnResult:
    try:
        return await handle_turn(
            request.session_id, request.message, client=client, retriever=retrieval
        )
    except EmptyPoolError as exc:
        # A configuration problem, not a runtime one -- say so precisely instead
        # of returning a generic 500 that sends someone hunting through logs.
        logger.error("chat request with no credentials configured: %s", exc)
        raise HTTPException(
            status_code=503,
            detail=(
                "No LLM credentials are configured. Set LLM_POOL in backend/.env "
                "(see .env.example)."
            ),
        ) from exc
    except AllProvidersExhausted as exc:
        logger.warning("chat request exhausted the pool: %s", exc)
        raise HTTPException(
            status_code=503,
            detail=(
                "Every model provider is rate-limited or unavailable right now. "
                "Please try again in a moment."
            ),
        ) from exc
