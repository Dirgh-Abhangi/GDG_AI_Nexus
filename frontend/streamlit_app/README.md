# Streamlit surface

A second front end for the Club FAQ Assistant, talking to the same running
FastAPI backend as the React app. No retrieval, no grounding gate, no slot
machine lives here: this is roughly 500 lines of view code over six HTTP
endpoints.

## Why this port is small

Streamlit re-runs the whole script on every click, which is what usually breaks
a ported chatbot. It works here because the assistant keeps nothing important in
process memory. The session, the transcript, the half-filled form and the facts
the user volunteered are all rows in Postgres, reached through `POST /api/chat`.
`st.session_state` holds only which turns to redraw and which message to send
next, so losing it costs nothing but scrollback.

## Run it

The backend must be up first.

```bash
# terminal 1
cd backend
.venv/Scripts/python -m uvicorn app.main:app --port 8010

# terminal 2
cd streamlit_app
.venv/Scripts/python -m streamlit run app.py
```

Then open http://localhost:8501.

If the backend is somewhere else, point at it:

```bash
BACKEND_URL=http://127.0.0.1:9000 .venv/Scripts/python -m streamlit run app.py
```

### First-time setup

```bash
cd streamlit_app
../backend/.venv/Scripts/python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
```

Deliberately a separate virtualenv from the backend's. The backend's dependency
set is sized for a Vercel Python function, and Streamlit plus pandas plus
pyarrow would push it past the bundle limit for a package the server never
imports.

## What is here

| File | Does |
|---|---|
| `app.py` | Page config, navigation, sidebar health, the backend status block |
| `client.py` | The only module that knows a network exists. Python twin of `frontend/src/lib/api.ts` |
| `views/chat.py` | Conversation, live form, citation popovers, confidence line |
| `views/dashboard.py` | The six stats endpoints as metrics, charts and tables |

## Parity with the React client

Everything graded is present: grounded answers with citations, the confidence
band, intent, multi-turn memory, the three agentic actions, clarification
buttons, and the dashboard.

Two differences worth knowing:

- **Editing a form field** posts one `PATCH` per changed field when you press
  Save, rather than on blur. Fewer requests, and one obvious commit point.
- **Only the newest form is editable.** Same rule as the React client: editing
  a form three messages back would contradict the transcript above it, and the
  backend holds one pending action per session anyway.

What it gives up is visual polish. The React client has a designed type scale,
an accent system and motion; this one looks like Streamlit. That is the trade,
and it is the right one for a Python-native demo.

## Tests

There is no separate test suite. The behaviour under test lives in the backend
and is covered there. To check that the views still render after a change:

```bash
.venv/Scripts/python -c "
import sys, pathlib; sys.path.insert(0, str(pathlib.Path('.').resolve()))
from streamlit.testing.v1 import AppTest
at = AppTest.from_file('app.py', default_timeout=180); at.run()
assert not at.exception, at.exception
print('ok')
"
```

`AppTest` runs the script headlessly against the live backend, so a broken
widget call or a moved field name surfaces as an exception rather than as a red
box someone notices during a demo.
