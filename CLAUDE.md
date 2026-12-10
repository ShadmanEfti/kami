# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Working rules

- Always work on a feature branch. Never commit, push, or merge — the user does that.
- Don't reverse a decision logged in `docs/decisions.md` without asking first.
- Ask before adding any new dependency (pip or npm).
- Keep `service.py` as the shared core; CLI (`chat.py`) and API stay thin.
- Never expose DB ids to users (turn numbers [n], memory numbers g1/1..n).
- Run `pytest -q` after backend changes; all tests must pass.
- Prefer small, reviewable diffs. Explain non-obvious changes in plain words.
- Edit files with the Edit tool, never via shell or Python scripts.

## What this is

KAMI (Knowledge-Aware Memory Interface) is a chat app over a local LLM (via
Ollama) that makes the model's context window inspectable and controllable:
every reply is stored with the exact system prompt, memories, and message
history that produced it, so a user can see why the model behaved a certain
way and change what reaches it next.

## Commands

```bash
# Run the CLI
python3 chat.py

# Run the API (interactive docs at /docs)
uvicorn api:app --reload

# Tests (temp SQLite db, mocked model — no Ollama needed, ~1s)
pip install -r requirements-dev.txt
pytest -q
pytest tests/test_api.py::test_name   # single test

# Extraction eval against the real local model (needs Ollama running)
python -m evals.run_extraction
```

Frontend (`web/`: Vite + React + TypeScript + Tailwind):

```bash
cd web
npm install
npm run dev      # dev server; proxies /api -> http://localhost:8000 (start the API first)
npm run build    # type-check (tsc -b) + production build
npm run lint     # eslint
```

`requirements.txt` is what KAMI needs to run; `requirements-dev.txt` adds
pytest/httpx and installs on top of it. There is no lint/format tooling
configured.

Set `KAMI_MODEL` to use an Ollama model other than the default
`qwen3.5:4b`. `kami.db` is created/migrated in place on startup — never
hand-edit its schema; add new columns through `db._migrate()`.

## Architecture

Both interfaces are thin wrappers over one core:

```
CLI (chat.py) ─┐
               ├─► service.py ─► context.py / memory.py / extractor.py ─► db.py / llm.py ─► SQLite / Ollama
API (api.py) ──┘
```

- **`service.py`** is the only place turn logic lives. Both `chat.py` and
  `api.py` call it; neither holds business logic of its own — the CLI only
  formats text, the API only maps requests/responses.
- **`context.py`** — `build_context()` is the _only_ function that decides
  what reaches the model (memories + history, with exclusions applied). Its
  output is pure data (no side effects), which is what makes snapshots,
  diffing, and `/context` possible.
- **`db.py`** is the only module touching SQLite. Every function opens its
  own connection and closes it; `add_turn()` writes the user message, the
  assistant reply, and the context snapshot in one transaction so a turn is
  saved whole or not at all (a failed/empty model reply saves nothing).
- **`memory.py`** has two read paths for one table: `list_memories()` (full
  rows, for the user) vs `get_active_memories()` (id + content only, for
  prompt injection). Keeping that distinction separate in the code is
  deliberate — the gap between what the user sees and what the model sees
  is the point of the project.
- **`extractor.py`** proposes memory candidates from a conversation; nothing
  it produces is ever written to `memories` directly (see Invariants).
- **`llm.py`** isolates the single call to Ollama — the one place to swap
  providers or mock in tests.
- **`errors.py`** defines typed exceptions (`NotFound`, `InvalidRequest`,
  `ModelUnavailable`, `EmptyReply`) raised by the core. `chat.py` prints
  them; `api.py` has one exception handler mapping them to 404/400/502.
  `InvalidRequest` also subclasses `ValueError` so the CLI's existing
  `except ValueError` still works.
- **`schemas.py`** holds the Pydantic request/response models for the API.

### Numbering scheme

Nothing user-facing is a raw database id:

- Replies are numbered `[1]`, `[2]`, … **per conversation**, derived (not
  stored) by counting assistant messages — `count_turns()` /
  `get_reply_id()` in `db.py`, `turn_numbers()` in `context.py`.
- Memories use stored, never-reused numbers: `g1, g2, …` for global
  memories (`conversation_id IS NULL`), `1, 2, …` scoped to one
  conversation. Forgetting soft-deletes (`is_active = 0`), so numbers stay
  monotonic and a stale client view can never act on the wrong row.
- Suggestions (`memory_candidates`) are numbered the same way and scoped the
  same way (global candidates + the current conversation's).

### Context snapshots

Every reply gets a row in `context_snapshots` (written inside `add_turn()`'s
transaction) holding the system prompt, memories, messages, the exact
payload sent, the model, options, and real token counts from Ollama
(`prompt_eval_count`/`eval_count`). `/context` **reads that stored record**
rather than rebuilding it — rebuilding would show today's memories/exclusions
instead of what the model actually saw at the time, which is exactly the
silent rewrite this project exists to prevent. Diffing two snapshots
(`diff_snapshots()`) separates expected growth (previous reply + new
question) from real changes (memory added/removed, turn excluded, etc.).

### Turn exclusion

`/exclude n` / `/include n` (and the `PUT`/`DELETE
.../turns/{turn}/exclusion` routes) keep a turn out of future requests
without deleting it — `excluded_turns` keyed by the reply's message id.
`build_context()` is the only place that consults this table; turn numbering
and history always read the unfiltered `messages` table, so excluding a turn
never renumbers anything else. Exclusion is whole-turn (user message + reply
together) to preserve the user/assistant alternation `add_turn()` guarantees.

## Invariants (don't break these)

- **Extraction never writes to `memories` directly.** `extract_candidates()`
  only produces rows in `memory_candidates`; a memory exists only after
  `/accept` (or the `/accept` API route) calls `accept_candidate()`.
- **No hard deletes on `memories` or their numbers.** Forgetting sets
  `is_active = 0`; reusing a number would let a stale client reference the
  wrong row.
- **A turn is saved whole or not at all.** Don't split the user-message
  insert, the reply insert, and the snapshot insert across separate
  transactions/commits.
- **`build_context()` is the single source of what the model sees.** Don't
  assemble a model payload anywhere else.
- **Column order is never relied on.** Because of in-place migrations
  (`db._migrate()`), a fresh db and a migrated db can have different column
  orders. All inserts name columns explicitly; all reads go through
  `dict(row)`.

## Testing conventions

- Tests mock `service.call_model` (not `llm.call_model` — patch where the
  name is _used_, i.e. imported into `service.py`) and point `db.DB_PATH` at
  a `tmp_path` file, so no test touches Ollama or `kami.db`.
- Tests assert on guarantees, not just routes/status codes: nothing is
  saved on model failure, nothing is active before `/accept`, numbers are
  never reused, an excluded turn leaves the next context.

## Design log

`docs/decisions.md` is a running, dated log of design decisions with
rejected alternatives and the reasoning behind each — check it before
proposing to change something that looks arbitrary (e.g. why SQLite, why
soft delete, why extraction is on-demand, why `num_ctx=8192`); it's likely
already been considered and the reasoning is recorded there.
