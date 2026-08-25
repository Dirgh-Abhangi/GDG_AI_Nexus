"""The conversation surface.

Streamlit re-runs this whole module on every interaction, which is normally what
breaks a ported chatbot: anything held in a local variable is gone by the time
the user clicks. It is survivable here because none of the assistant's real
state lives in the process. The session, the transcript, the slot values of a
half-filled form and the facts the user volunteered are all rows in Postgres,
reached through one HTTP call. ``st.session_state`` holds only what the *view*
needs: which turns to redraw, and which message to send next.
"""

from __future__ import annotations

import streamlit as st

import client

ASSISTANT_AVATAR = ":material/hub:"

# The three behaviours worth showing an evaluator: a grounded answer with
# sources, an agentic action that fills a form, and a question the assistant has
# to disambiguate rather than guess at.
SUGGESTIONS = [
    "What teams are available in the club?",
    "Register me for the GenAI workshop",
    "What is the email?",
]

BAND_COLOR = {"high": "green", "medium": "orange", "low": "red"}


def _init_state() -> None:
    st.session_state.setdefault("session_id", None)
    st.session_state.setdefault("entries", [])
    # Set by the option and suggestion buttons. A button click is its own rerun,
    # so it cannot send directly; it queues the text and the next pass sends it.
    st.session_state.setdefault("queued", None)


def reset_conversation() -> None:
    st.session_state.session_id = None
    st.session_state.entries = []
    st.session_state.queued = None


# --- rendering ---------------------------------------------------------------


def _confidence_caption(turn: dict) -> str:
    band = turn.get("confidence_band", "low")
    color = BAND_COLOR.get(band, "grey")
    parts = [
        f":{color}[{band} {turn.get('confidence', 0.0):.0%}]",
        turn.get("intent", ""),
        f"{turn.get('latency_ms', 0)} ms",
    ]
    if turn.get("provider"):
        parts.append(turn["provider"])
    if not turn.get("dense_used", False):
        parts.append("lexical only")
    return " · ".join(part for part in parts if part)


def _render_citations(turn: dict) -> None:
    citations = turn.get("citations") or []
    if not citations:
        return
    # One popover per source, so provenance is one click away rather than a wall
    # of quoted text under every answer.
    columns = st.columns(min(len(citations), 4))
    for index, citation in enumerate(citations):
        with columns[index % len(columns)]:
            with st.popover(citation["chunk_id"], width="stretch"):
                st.caption(citation["source_label"])
                st.write(citation["text"])


def _render_form(turn: dict, entry_index: int, live: bool) -> None:
    """The form the assistant is filling in, as the user watches.

    Only the newest form is editable. Editing one three messages back would
    silently contradict the transcript above it, and the backend holds a single
    pending action per session anyway.
    """
    fields = turn.get("action_fields") or []
    if not fields:
        return

    filled = sum(1 for field in fields if field["filled"])
    state = turn.get("action_state") or ""
    title = turn.get("action_title") or "Form"
    st.caption(f"**{title}** · {filled}/{len(fields)} filled · {state}")

    if not live or state in {"completed", "cancelled"}:
        for field in fields:
            mark = "check" if field["filled"] else "pending"
            value = field["value"] or "not set"
            st.caption(f"{field['label']}: {value} ({mark})")
        return

    with st.form(key=f"form-{entry_index}"):
        edited: dict[str, str] = {}
        for field in fields:
            label = field["label"] + ("" if field["required"] else " (optional)")
            # The value is part of the widget key so a value the assistant
            # collects on a later turn actually replaces what is on screen.
            # With a stable key Streamlit would keep showing the stale one.
            key = f"field-{entry_index}-{field['name']}-{field['value']}"
            if field["options"]:
                options = list(field["options"])
                current = field["value"] if field["value"] in options else None
                chosen = st.selectbox(
                    label,
                    options,
                    index=options.index(current) if current else None,
                    key=key,
                    placeholder="Not set",
                )
                edited[field["name"]] = chosen or ""
            else:
                edited[field["name"]] = st.text_input(label, value=field["value"] or "", key=key)

        save_column, discard_column = st.columns(2)
        save = save_column.form_submit_button("Save changes", width="stretch")
        discard = discard_column.form_submit_button("Discard form", width="stretch")

    if save:
        _save_edits(turn, fields, edited, entry_index)
    elif discard:
        _discard(turn, entry_index)


def _save_edits(turn: dict, fields: list[dict], edited: dict[str, str], entry_index: int) -> None:
    changed = {
        field["name"]: edited[field["name"]].strip()
        for field in fields
        if edited[field["name"]].strip() != (field["value"] or "")
    }
    if not changed:
        return

    form = None
    try:
        for name, value in changed.items():
            # Each PATCH returns the whole form, so the last response is the
            # authoritative state, including the reset to "collecting" that
            # editing an already-confirmed form triggers on the backend.
            form = client.edit_field(turn["session_id"], name, value)
    except client.ApiError as exc:
        st.session_state.entries.append({"kind": "error", "text": str(exc)})
        st.rerun()

    if form:
        entry = st.session_state.entries[entry_index]
        entry["turn"] = {
            **entry["turn"],
            "action_fields": form["fields"],
            "action_state": form["state"],
        }
    st.rerun()


def _discard(turn: dict, entry_index: int) -> None:
    try:
        client.cancel_form(turn["session_id"])
    except client.ApiError as exc:
        st.session_state.entries.append({"kind": "error", "text": str(exc)})
        st.rerun()

    entry = st.session_state.entries[entry_index]
    entry["turn"] = {**entry["turn"], "action_state": "cancelled"}
    st.session_state.entries.append(
        {"kind": "note", "text": "Form discarded. Nothing was submitted."}
    )
    st.rerun()


def _live_form_index() -> int:
    for index in range(len(st.session_state.entries) - 1, -1, -1):
        entry = st.session_state.entries[index]
        if entry["kind"] == "bot" and entry["turn"].get("action_fields"):
            return index
    return -1


def _render_history() -> None:
    live_index = _live_form_index()

    for index, entry in enumerate(st.session_state.entries):
        if entry["kind"] == "user":
            with st.chat_message("user"):
                st.markdown(entry["text"])

        elif entry["kind"] == "bot":
            turn = entry["turn"]
            with st.chat_message("assistant", avatar=ASSISTANT_AVATAR):
                if turn.get("refused"):
                    st.warning(turn["answer"])
                else:
                    # The answer prompt picks the shape that reads best: prose,
                    # a list, a table. st.markdown is what makes that
                    # instruction worth giving.
                    st.markdown(turn["answer"])

                _render_form(turn, index, live=index == live_index)
                _render_citations(turn)
                st.caption(_confidence_caption(turn))

        elif entry["kind"] == "note":
            st.caption(entry["text"])

        else:
            st.error(entry["text"])


def _render_intro(health: dict | None) -> None:
    st.subheader("Ask about the club.")
    st.caption(
        "Answers come only from the club knowledge base, with sources attached. "
        "When the answer is not in there, it says so instead of guessing. Ask it "
        "to register you for an event and you can watch the form fill in."
    )
    columns = st.columns(len(SUGGESTIONS))
    for column, suggestion in zip(columns, SUGGESTIONS, strict=True):
        if column.button(suggestion, width="stretch"):
            st.session_state.queued = suggestion
            st.rerun()

    if health:
        detail = (
            "hybrid retrieval active" if health.get("dense_retrieval") else "lexical retrieval only"
        )
        st.caption(f"{health.get('chunks', 0)} knowledge chunks, {detail}")


# --- the turn ----------------------------------------------------------------


def _send(message: str) -> None:
    # Drawn before the call so the user sees their own message and a spinner
    # while the turn runs. The rerun that follows redraws both from history.
    with st.chat_message("user"):
        st.markdown(message)

    with st.chat_message("assistant", avatar=ASSISTANT_AVATAR):
        with st.spinner("Thinking"):
            try:
                turn = client.send_message(message, st.session_state.session_id)
            except client.ApiError as exc:
                st.session_state.entries.extend(
                    [
                        {"kind": "user", "text": message},
                        {"kind": "error", "text": str(exc)},
                    ]
                )
                st.rerun()

    st.session_state.session_id = turn["session_id"]
    st.session_state.entries.extend(
        [{"kind": "user", "text": message}, {"kind": "bot", "turn": turn}]
    )
    st.rerun()


def render(health: dict | None) -> None:
    _init_state()

    # Chat reads badly at full width and the dashboard needs it. One page config
    # governs both, so the chat page narrows itself instead.
    st.markdown("<style>.block-container{max-width:52rem;}</style>", unsafe_allow_html=True)

    if not st.session_state.entries and not st.session_state.queued:
        _render_intro(health)

    _render_history()

    # A turn that ends on a specific choice offers exactly those choices, so the
    # user need not retype a name the assistant must then match back.
    last = st.session_state.entries[-1] if st.session_state.entries else None
    if last and last["kind"] == "bot" and last["turn"].get("options"):
        options = last["turn"]["options"]
        columns = st.columns(min(len(options), 3))
        for index, option in enumerate(options):
            clicked = columns[index % len(columns)].button(
                option,
                key=f"option-{len(st.session_state.entries)}-{index}",
                width="stretch",
            )
            if clicked:
                st.session_state.queued = option
                st.rerun()

    typed = st.chat_input("Ask about teams, events, joining, rules", max_chars=2000)

    queued = st.session_state.queued
    st.session_state.queued = None
    message = (typed or queued or "").strip()
    if message:
        _send(message)
