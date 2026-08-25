# AI_Bot_GDG

A grounded AI FAQ assistant for GDG On Campus. It answers questions strictly
from a fixed club knowledge base, cites its sources, scores its own
confidence, classifies user intent, and performs actions such as event
registration.

## Status

Phase 1 is in progress. Milestones M0 (foundation), M1 (LLM key pool),
All seven milestones are complete: foundation, LLM key pool, hybrid retrieval,
the grounded turn pipeline, agentic actions with clarification, the chat API and
React UI, the dashboard, and the golden evaluation.

- [x] M0 - Foundation
- [x] M1 - LLM key pool + provider client
- [x] M2 - Hybrid retrieval
- [x] M3 - Grounded turn pipeline
- [x] M4 - Agentic actions + conversational clarification
- [x] M5 - Chat API + React UI
- [x] M6 - Dashboard
- [x] M7 - Golden eval + tuning

## Setup

Uses [`uv`](https://docs.astral.sh/uv/) for Python environment and package
management.

Start the database first. It is Postgres with the `pgvector` extension, matching
what Neon runs in production, on port **15432** so it cannot collide with other
local Postgres containers:

```
docker compose up -d
```

Then set up the backend:

```
cd backend
uv venv --python 3.12
uv pip install -e ".[dev]"
cp .env.example .env
./.venv/Scripts/alembic.exe upgrade head
./.venv/Scripts/python.exe -m app.kb.seed
```

Retrieval works at this point using BM25 alone. To enable the dense leg, set
`GEMINI_API_KEY` in `backend/.env` and embed the corpus:

```
./.venv/Scripts/python.exe -m app.kb.embed_chunks
```

This is a separate step from seeding on purpose: seeding is free and offline,
embedding costs an API call per chunk. Re-seeding clears the embedding of any
chunk whose text changed, so a later run only re-embeds what actually moved.

Settings are read once at startup and cached, so **restart the backend after
editing `.env`** - a server started before you added credentials keeps
reporting "No LLM credentials are configured" no matter what the file says.
`GET /api/health` shows what the running process actually loaded:
`pool_entries: 0` means the process is stale, not the file.

Fill in the values in `backend/.env` after copying it (see the comments in
`.env.example` for what each setting does).

Python is pinned to 3.12 to match Vercel's Python runtime, even though newer
versions work fine locally.

## Testing

```
./.venv/Scripts/python.exe -m pytest
```

Two marker groups are excluded from the default run via `addopts` in
`pyproject.toml`, so the everyday suite needs no network and no container:

- `live` — hits real LLM provider APIs. Run with `-m live`.
- `pg` — needs the Postgres container up. Run with `-m pg`.

Everything else runs against in-memory SQLite. Embeddings are stored through a
custom column type that renders as `vector(768)` on Postgres and as raw float32
bytes on SQLite, which is what keeps the fast offline path available.

## Running it

Two processes. Backend:

```
cd backend
./.venv/Scripts/python.exe -m uvicorn app.main:app --reload --port 8010
```

Frontend:

```
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The dev server proxies `/api` to port 8010, so
there is no CORS to configure locally.

There is a second front end in `streamlit_app/`, a Python client over the same
endpoints. Useful when you want the demo without Node, and the operations view
reads better there:

```
cd streamlit_app
./.venv/Scripts/python.exe -m streamlit run app.py
```

See `streamlit_app/README.md` for first-time setup.

`GET /api/health` reports chunk count, how many are embedded, and how many
pool entries are configured — `embedded_chunks: 0` means retrieval is running
lexical-only, which looks like worse answers rather than an outage.

There is also a console REPL, useful for testing without a browser:

```
cd backend
./.venv/Scripts/python.exe -m app.agent.repl
```

## Evaluation

The golden set at `backend/tests/eval/golden.yaml` is what decides whether this
works: 43 grounded questions with their expected fact and source, 15 out-of-scope
questions that must be refused, and 6 multi-turn conversations testing reference
resolution.

It is scored asymmetrically. A grounded question the assistant cannot answer is a
soft failure: it was unhelpful. An out-of-scope question it *answers* is a hard
failure: it fabricated, which is the one thing this system exists to prevent. The
live suite requires 85% on the former and 100% on the latter.

```
pytest -m pg                # retrieval recall, no credentials needed
pytest -m live              # the whole pipeline against a real model
```

Retrieval recall runs offline because it is a necessary condition for a correct
answer: if the right chunk never reaches the model, no prompt work will fix the
reply. Recall@5 is 43/43, top-1 is 39/43, and recall holds at 43/43 with the
embeddings provider mocked out entirely, which is the failure mode most likely to
happen quietly in production.

Last live run, against Groq `openai/gpt-oss-120b` with Gemini embeddings:

```
grounded     43/43   every answerable question, right fact and right source
refused      15/15   every unanswerable one withheld
multi-turn    7/7    every reference resolved or clarified
```

### Tuning

```
python -m scripts.tune collect   # live, records per-case signals to JSON
python -m scripts.tune search    # offline, grid-searches over that recording
python -m scripts.tune search --write   # applies the result to grounding.py
```

Collection and search are separate on purpose. The search evaluates hundreds of
configurations, and re-running the model for each would be slow, costly and
non-deterministic; recording the signals once makes tuning reproducible.

## Architecture

```
backend/app/
  api/     - HTTP layer: FastAPI routes and request/response schemas
  agent/   - Turn pipeline: intent classification, grounding, actions
  llm/     - Provider pool client: rotation, cooldowns, request handling
  kb/      - Knowledge base: chunking, seeding, retrieval
  db/      - SQLAlchemy models and session management
```

## Design notes

- Anti-fabrication is enforced in code, not in the prompt: citations are
  validated against the retrieved set and a refusal gate fires when
  grounding is weak, so the model cannot talk its way past it.
- Slot filling for actions lives in the `pending_actions` table rather than
  the model's context window, because that is where conversational
  form-filling usually breaks.
- Knowledge-base chunks use stable human-readable IDs (`team.aiml`) since
  those IDs are cited to users and asserted on by the eval suite.
