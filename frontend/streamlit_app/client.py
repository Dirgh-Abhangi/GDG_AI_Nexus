"""Thin HTTP client over the FastAPI backend.

This is the Python twin of ``frontend/src/lib/api.ts``, and it is deliberately
the only file in this app that knows a network exists. Everything else works in
plain dicts, so swapping the transport later -- calling ``handle_turn`` in
process, say -- touches one module.

Kept as hand-written calls rather than a generated client for the same reason
the TypeScript version is: the surface is six endpoints, and a break here should
read as an obvious error rather than a silent schema drift.
"""

from __future__ import annotations

import os
from typing import Any

import requests

DEFAULT_BASE_URL = "http://127.0.0.1:8010"

#: Generous, because a turn can wait on a provider that is cooling down before
#: the pool rotates to a healthy one. A short timeout here would surface as
#: "backend is down" for something that was about to succeed.
TIMEOUT_SECONDS = 90


class ApiError(RuntimeError):
    """A backend response we should show the user verbatim.

    ``status`` is 0 for transport failures, which is how the caller tells "the
    server said no" apart from "there was no server".
    """

    def __init__(self, message: str, status: int = 0) -> None:
        super().__init__(message)
        self.status = status


def base_url() -> str:
    return os.environ.get("BACKEND_URL", DEFAULT_BASE_URL).rstrip("/")


def _detail(response: requests.Response) -> str:
    """Pull the human-readable reason out of a FastAPI error body.

    The endpoints raise ``HTTPException(detail=...)`` with sentences meant for a
    person -- "No LLM credentials are configured", "Every model provider is
    rate-limited". Surfacing those beats a generic failure message, because they
    say what to go and fix.
    """
    try:
        body: Any = response.json()
    except ValueError:
        return f"Request failed ({response.status_code})"

    detail = body.get("detail") if isinstance(body, dict) else None
    if isinstance(detail, str):
        return detail
    if isinstance(detail, list) and detail:
        first = detail[0]
        if isinstance(first, dict) and first.get("msg"):
            return str(first["msg"])
    return f"Request failed ({response.status_code})"


def _request(method: str, path: str, **kwargs: Any) -> Any:
    url = f"{base_url()}{path}"
    try:
        response = requests.request(method, url, timeout=TIMEOUT_SECONDS, **kwargs)
    except requests.RequestException as exc:
        raise ApiError(f"Could not reach the backend at {base_url()}. Is it running?", 0) from exc

    if not response.ok:
        raise ApiError(_detail(response), response.status_code)
    if not response.content:
        return None
    return response.json()


def send_message(message: str, session_id: str | None) -> dict:
    """One turn. Returns the whole ``TurnResult``, not just the answer text."""
    return _request("POST", "/api/chat", json={"message": message, "session_id": session_id})


def health() -> dict:
    return _request("GET", "/api/health")


def edit_field(session_id: str, field: str, value: str) -> dict:
    """Correct one collected value without re-explaining it in conversation."""
    return _request("PATCH", f"/api/actions/{session_id}/fields/{field}", json={"value": value})


def cancel_form(session_id: str) -> None:
    _request("DELETE", f"/api/actions/{session_id}")


def stats(name: str) -> Any:
    """One of: overview, intents, actions, unanswered, pool, confidence, forms."""
    return _request("GET", f"/api/stats/{name}")


def refresh_knowledge_base() -> dict:
    """Reload the chunk store from the database without restarting the server."""
    return _request("POST", "/api/admin/refresh")
