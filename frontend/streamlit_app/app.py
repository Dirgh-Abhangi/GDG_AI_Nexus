"""Streamlit front end for the Club FAQ Assistant.

A second face on the running FastAPI backend, not a second implementation. Every
behaviour that matters -- retrieval, the grounding gate, slot filling, the
confidence blend -- stays on the server and is reached through the same
endpoints the React client calls. That is what the API boundary was for: adding
a surface should not mean forking the engine.

Run the backend first, then:

    streamlit run streamlit_app/app.py

Set BACKEND_URL if the backend is not on port 8010.
"""

from __future__ import annotations

import streamlit as st

import client
from views import chat, dashboard

st.set_page_config(
    page_title="Club FAQ Assistant",
    page_icon=":material/forum:",
    layout="wide",
    initial_sidebar_state="expanded",
)

#: Long enough that switching pages does not re-poll, short enough that a
#: knowledge base rebuild shows up without restarting the app.
HEALTH_CACHE_SECONDS = 15


@st.cache_data(ttl=HEALTH_CACHE_SECONDS, show_spinner=False)
def _health() -> dict:
    return client.health()


def _render_sidebar(health: dict | None, error: str | None) -> None:
    """Status, below the navigation links Streamlit puts at the top."""
    with st.sidebar:
        st.divider()

        if error:
            st.error(error)
            st.caption("Start the backend with:")
            st.code(
                "cd backend\n.venv/Scripts/python -m uvicorn app.main:app --port 8010",
                language="bash",
            )
        elif health:
            st.success(f"Backend {health.get('status', 'ok')}")
            retrieval = "Hybrid" if health.get("dense_retrieval") else "Lexical only"
            providers = ", ".join(health.get("providers") or []) or "none"
            st.caption(
                f"{health.get('chunks', 0)} chunks loaded, "
                f"{health.get('embedded_chunks', 0)} embedded  \n"
                f"{retrieval} retrieval  \n"
                f"{health.get('pool_entries', 0)} pool entries: {providers}"
            )

            # A stale index answers confidently out of a corpus that no longer
            # exists, which is exactly the failure the rest of the system is
            # built to prevent. It gets a button, not a log line.
            if health.get("knowledge_base_stale"):
                st.warning(
                    f"Serving {health.get('chunks', 0)} chunks while the database "
                    f"holds {health.get('chunks_in_database', 0)}."
                )
                if st.button("Rebuild index", width="stretch"):
                    try:
                        client.refresh_knowledge_base()
                    except client.ApiError as exc:
                        st.error(str(exc))
                    else:
                        _health.clear()
                        st.rerun()

        st.divider()
        if st.button("New conversation", width="stretch"):
            chat.reset_conversation()
            st.rerun()
        if st.session_state.get("session_id"):
            st.caption(f"Session {st.session_state.session_id[:8]}")
        st.caption(f"Backend: {client.base_url()}")


try:
    current_health: dict | None = _health()
    health_error: str | None = None
except client.ApiError as exc:
    current_health, health_error = None, str(exc)

# Built before the sidebar body so the navigation links land above the status
# block rather than under it.
page = st.navigation(
    [
        st.Page(
            lambda: chat.render(current_health),
            title="Chat",
            icon=":material/forum:",
            url_path="chat",
            default=True,
        ),
        st.Page(
            dashboard.render,
            title="Dashboard",
            icon=":material/monitoring:",
            url_path="dashboard",
        ),
    ]
)

_render_sidebar(current_health, health_error)
page.run()
