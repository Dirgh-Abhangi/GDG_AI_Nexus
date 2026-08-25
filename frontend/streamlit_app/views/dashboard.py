"""Operations view over the same six stats endpoints the React dashboard uses.

This is the half of the port that gains something. The React version hand-builds
a stat tile, a bar, a histogram and four tables; here they are one call each, so
the interesting question stops being "does the chart render" and goes back to
being "what do these numbers say".

The one that earns its place is **knowledge gaps**: every question the assistant
refused, with the reason it refused. A refusal is not a bug, it is the design
working, and the list is what turns that claim into something checkable.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

import client

#: Short enough that a demo conversation shows up when you switch tabs, long
#: enough that flipping between tabs is not six requests each time.
CACHE_SECONDS = 10


@st.cache_data(ttl=CACHE_SECONDS, show_spinner=False)
def _stats(name: str) -> Any:
    return client.stats(name)


def _frame(rows: list[dict], columns: dict[str, str]) -> pd.DataFrame:
    """Select and rename columns, tolerating an empty result."""
    if not rows:
        return pd.DataFrame(columns=list(columns.values()))
    frame = pd.DataFrame(rows)
    present = {key: label for key, label in columns.items() if key in frame.columns}
    return frame[list(present)].rename(columns=present)


def _compact(value: Any) -> str:
    """Render a slot payload as one readable cell rather than a nested object."""
    if isinstance(value, dict):
        return ", ".join(f"{key}={item}" for key, item in value.items())
    if isinstance(value, list):
        return ", ".join(str(item) for item in value)
    return "" if value is None else str(value)


def _overview(data: dict) -> None:
    top = st.columns(4)
    top[0].metric("Sessions", data.get("sessions", 0))
    top[1].metric("Messages", data.get("messages", 0))
    top[2].metric(
        "Avg confidence",
        f"{data['avg_confidence']:.0%}" if data.get("avg_confidence") else "n/a",
    )
    top[3].metric(
        "Avg latency",
        f"{data['avg_latency_ms']} ms" if data.get("avg_latency_ms") else "n/a",
    )

    bottom = st.columns(4)
    bottom[0].metric("Refusal rate", f"{data.get('refusal_rate', 0.0):.0%}")
    bottom[1].metric("Actions completed", data.get("actions_completed", 0))
    bottom[2].metric("Registrations", data.get("registrations", 0))
    bottom[3].metric("Open gaps", data.get("open_gaps", 0))

    st.caption(
        f"{data.get('user_messages', 0)} asked · "
        f"{data.get('assistant_messages', 0)} answered · "
        f"{data.get('refusals', 0)} refused · "
        f"{data.get('total_tokens', 0):,} tokens"
    )


def _distributions() -> None:
    left, right = st.columns(2)

    with left:
        st.caption("Intent classification")
        intents = _stats("intents")
        if intents:
            frame = pd.DataFrame(intents).set_index("intent")
            st.bar_chart(frame["count"], height=260)
        else:
            st.caption("No turns recorded yet.")

    with right:
        st.caption("Confidence distribution")
        bands = _stats("confidence")
        if bands and any(row["count"] for row in bands):
            frame = pd.DataFrame(bands).set_index("band")
            st.bar_chart(frame["count"], height=260)
        else:
            st.caption("No answers scored yet.")


def _actions_tab() -> None:
    rows = _stats("actions")
    for row in rows:
        row["payload"] = _compact(row.get("payload"))
    frame = _frame(
        rows,
        {
            "created_at": "When",
            "action_name": "Action",
            "status": "Status",
            "payload": "Collected",
            "result_ref": "Reference",
            "error": "Error",
        },
    )
    st.dataframe(frame, width="stretch", hide_index=True)
    if frame.empty:
        st.caption("No actions have run. Try asking it to register you for an event.")


def _gaps_tab() -> None:
    st.caption(
        "Questions the assistant would not answer, and why. This is the "
        "knowledge base's to-do list, not an error log."
    )
    frame = _frame(
        _stats("unanswered"),
        {
            "created_at": "When",
            "query": "Question",
            "intent": "Intent",
            "reason": "Reason",
            "top_score": "Top score",
            "resolved": "Resolved",
        },
    )
    st.dataframe(frame, width="stretch", hide_index=True)
    if frame.empty:
        st.caption("Nothing refused yet.")


def _forms_tab() -> None:
    st.caption("Forms mid-flight. This is the backend's view of what the bot has filled in so far.")
    rows = _stats("forms")
    for row in rows:
        row["collected"] = _compact(row.get("collected"))
        row["missing"] = _compact(row.get("missing"))
    frame = _frame(
        rows,
        {
            "updated_at": "Updated",
            "action_name": "Action",
            "state": "State",
            "collected": "Collected",
            "missing": "Still missing",
            "session_id": "Session",
        },
    )
    st.dataframe(frame, width="stretch", hide_index=True)
    if frame.empty:
        st.caption("No form is open.")


def _pool_tab() -> None:
    st.caption(
        "One row per provider key. Entries carry only the last four characters "
        "of a key, never the key itself."
    )
    frame = _frame(
        _stats("pool"),
        {
            "entry_id": "Entry",
            "provider": "Provider",
            "account_label": "Account",
            "status": "Status",
            "success_count": "OK",
            "rate_limit_count": "429s",
            "error_count": "Errors",
            "total_tokens": "Tokens",
            "cooldown_until": "Cooling until",
            "last_used_at": "Last used",
            "last_error": "Last error",
        },
    )
    st.dataframe(frame, width="stretch", hide_index=True)


def render() -> None:
    header, refresh = st.columns([5, 1])
    header.subheader("Operations")
    if refresh.button("Refresh", width="stretch"):
        _stats.clear()
        st.rerun()

    try:
        overview = _stats("overview")
    except client.ApiError as exc:
        st.error(str(exc))
        return

    _overview(overview)
    st.divider()
    _distributions()
    st.divider()

    actions, gaps, forms, pool = st.tabs(["Actions", "Knowledge gaps", "Live forms", "Pool health"])
    with actions:
        _actions_tab()
    with gaps:
        _gaps_tab()
    with forms:
        _forms_tab()
    with pool:
        _pool_tab()
