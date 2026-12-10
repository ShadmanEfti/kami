# KAMI — Knowledge-Aware Memory Interface

A chat interface that makes the model's context window visible and
controllable.

A chat app over a local LLM that shows you exactly what the model saw,
and lets you change what it sees next.

![KAMI GUI demo: the memory tab, then a chat where the user excludes a turn in which the model guessed their name, and the context panel shows that turn as excluded under "Changed since"](docs/demo-gui.gif)

## The problem

Every chatbot decides, invisibly, what reaches the model: which past
messages, which remembered facts, which system instructions. That
layer shapes every answer you get, and you can neither see it nor
change it. When the model recalls something you would rather it
forgot, or forgets something you told it, there is nothing to inspect.

KAMI treats context as the primary object. Every reply is stored with
the exact context that produced it, so you can **see** what the model
received, **explain** why its behaviour changed between two turns, and
**control** what reaches it next.

## What works today

- CLI chat against a local LLM via Ollama — no API keys, fully offline
- **Web GUI (React)** over the same API: streaming chat, a context
  panel, memory controls and turn exclusion (in progress; see Visual
  Interface below)
- **HTTP API (FastAPI)** exposing every CLI capability, with
  interactive docs at `/docs`
- Conversations persisted in SQLite, resumable from a numbered menu
  with timestamps and previews
- **Per-reply context snapshots:** every reply is saved together with
  the system prompt, memories and history that produced it, plus the
  model, its options and the real token count Ollama reports
- **`/context [n]`** shows what the model saw for reply `[n]`, split
  into system prompt, memories and messages, and ends with what
  changed since the turn before
- **`/exclude n` / `/include n`** keep a turn out of the model's
  context, or put it back, without deleting anything
- Manual memory: store, list, and forget facts with slash commands
- **Automatic extraction, user-approved:** `/extract` asks the model to
  suggest memories from what you said; nothing is saved until you
  `/accept` it, and `/reject` stops the same suggestion coming back
- **Scoped memory:** a memory applies to every conversation by default
  (`g1`, `g2`, …), or only to the current one with `here` (`1`, `2`, …)

## Visual Interface (in progress)

The GUI is a React app in `web/` that talks to the FastAPI layer below.
It adds no turn logic of its own: everything it shows comes from the
API, and the CLI still works unchanged.

- **Live streaming.** Replies appear as they are generated, with a Stop
  button. A turn is saved only when the reply completes, so a stopped
  or interrupted reply saves nothing.
- **Context panel.** Shows the _stored_ snapshot for a turn (system
  prompt, memories, messages, tokens against the window), never a
  rebuild. It follows the latest reply, or you can pin a turn to keep
  looking at it. "Changed since [n−1]" explains what differs from the
  turn before, and "Show raw payload" reveals the exact request sent to
  the model.
- **Memory tab.** Add a memory (every chat, or this chat only), forget
  one with an inline confirmation, run extraction, then accept
  (choosing the scope) or reject each suggestion.
- **Turn exclusion.** Keep a turn out of the model's context, or put it
  back, from the chat itself. Like the memory controls, it takes effect
  from the next reply; past snapshots are never altered.

## Phase 5 (in progress): API layer

KAMI's core sits behind a service layer shared by the CLI and an HTTP
API. Both interfaces call the same functions, so a rule fixed once
holds everywhere — and the GUI is built on this API.

```
React (web/) → FastAPI (api.py) → service.py → SQLite / Ollama
CLI (chat.py) ───────────────────► service.py
```

What building it changed:

- **Errors are typed, not printed.** The core raises `NotFound`,
  `InvalidRequest`, `ModelUnavailable` or `EmptyReply`; the CLI prints
  them, the API maps them to `404` / `400` / `502`.
- **Row ids no longer leak.** Memories and suggestions are referred to
  by scoped numbers that are stored and never reused, so a stale view
  can't act on the wrong memory. Database ids stay internal.
- **Context is data.** The context endpoint returns the snapshot and the
  diff as JSON, including `context_usage` (prompt tokens / context
  window), so a client can warn before replies get cut off.

## Milestone 2: Context Version Control

Forgetting a memory used to leave a gap. If a fact had already been
said in the conversation, it was still in the history the model
receives, and the model could repeat it. Phase 4 makes that layer
visible and editable.

![KAMI demo: the user tells the model their name, the model repeats it, the user excludes those turns, the model no longer knows it, and /context shows exactly which messages were removed](docs/demo-context.gif)

Each reply now has a stored record of its context. `/context` shows it
in three segments, and compares it with the previous turn:

```
Context for [3] · qwen3.5:4b · 59 / 8,192 tokens · hash 8b2a484f

-- System prompt --
You are a helpful assistant.

-- Memories (2) --
 [g8] Learning AI engineering through building projects.
 [g9] mercedes and porsche i love most

-- Messages (1) --
 [3] You:       what is my name? reply in one line.

-- Changed since [2] --
 tokens    85 -> 59 (-26)
 messages  + [3] You: what is my name? reply in one line.
 messages  - [1] You: what is my name? reply in one line.
 messages  - [1] Assistant: Your name is Kabir.
 messages  - [2] You: what is my name? reply in one line.
```

What building and testing it showed:

- **Over-applied memory is visible.** With a stored memory about
  liking Porsche, the model worked cars into replies about coffee art
  and claimed _Red Dead Redemption 2_ has Porsche physics. The
  "Changed since" section showed the memory arriving at exactly the
  turn the behaviour started.
- **Forgetting is not enough.** With a memory forgotten but the
  history intact, the model once repeated the fact and once refused
  to. Excluding the turns removed it reliably.
- **Token counts are real, not estimated.** Ollama's
  `prompt_eval_count` was probed before use: an identical request
  repeated gave the same count, and a new turn grew it by the added
  content. One probe on one Ollama version, not a guarantee.

These come from hand-tested conversations, not a benchmark. Full
reasoning for every choice is in [docs/decisions.md](docs/decisions.md).

## Milestone 1: Memory System

![KAMI memory demo: the model suggests memories, the user accepts one and rejects one, a new conversation recalls the accepted fact, and after /forget a fresh conversation no longer knows it](docs/demo.gif)

The model suggests what to remember; the user decides. Extracted
memories land in a separate `memory_candidates` table and only reach
the prompt after explicit approval — the silent, self-deciding
behaviour KAMI exists to expose is turned into something you review.

What testing found with `llama3.2:3b`:

- Every fact stated in the test conversations was suggested.
- Every rejected suggestion was a model error: copying an existing
  memory into a "new" suggestion, or inventing a fact.
- The model copied existing memories **even with an explicit prompt
  rule against it.** A rule in the prompt is not a control; approval
  caught every case.

KAMI has since moved to `qwen3.5:4b`, which copies far less but misses
more. On the extraction eval it scores **recall 5/9** with **2/2**
no-fact cases clean: 4/4 on plainly stated facts, 1/5 when a fact
shares a message with a request.

## Run it

Requires Python 3.9+, Node.js and [Ollama](https://ollama.com). Start
the three pieces in this order:

```bash
# 1. Backend (from the repo root)
git clone https://github.com/ShadmanEfti/kami.git
cd kami
pip install -r requirements.txt
uvicorn api:app --reload

# 2. Frontend (new terminal)
cd web && npm install && npm run dev

# 3. Ollama (keep it running)
ollama pull qwen3.5:4b
```

Open the URL Vite prints. In development it proxies `/api` to the
backend on port 8000, so start the backend first. The API starts even
if Ollama is not running; `/health` then reports `degraded` and chat
requests fail until the model is available.

## CLI

Prefer the terminal? The same core runs without the web app:

```bash
ollama pull qwen3.5:4b
git clone https://github.com/ShadmanEfti/kami.git
cd kami
pip install -r requirements.txt
python3 chat.py
```

The database is created on first run, and upgraded in place when the
schema changes. To use another Ollama model, set `KAMI_MODEL`.

## Commands

| Command                   | Description                                           |
| ------------------------- | ----------------------------------------------------- |
| `/context [n]`            | Show what the model saw for reply n (default: latest) |
| `/exclude <n>`            | Keep turn n out of the model's context                |
| `/include <n>`            | Put turn n back into context                          |
| `/remember [here] <text>` | Store a memory (`here` = this conversation only)      |
| `/memories`               | List memories visible here, with source and scope     |
| `/forget <ref>`           | Forget a memory, e.g. `/forget g2` or `/forget 1`     |
| `/extract`                | Suggest memories from this conversation               |
| `/pending`                | List suggestions waiting for a decision               |
| `/accept <n> [here]`      | Save a suggestion (`here` = this conversation only)   |
| `/reject <n>`             | Discard a suggestion and block it from returning      |
| `/help`                   | Show available commands                               |

Anything not starting with `/` is sent to the model. Replies are
numbered `[1]`, `[2]`, … per conversation. Global memories are
`g1`, `g2`, …; memories scoped to a conversation are `1`, `2`, … within
it. Numbers are never reused after a memory is forgotten.

## API

```bash
uvicorn api:app --reload
# interactive docs: http://localhost:8000/docs
```

| Method      | Path                                           | Purpose                                  |
| ----------- | ---------------------------------------------- | ---------------------------------------- |
| GET         | `/health`                                      | API and model status (`ok` / `degraded`) |
| GET, POST   | `/conversations`                               | List / create conversations              |
| GET, POST   | `/conversations/{id}/messages`                 | History / send a message                 |
| GET, POST   | `/memories`                                    | Global memories                          |
| DELETE      | `/memories/{ref}`                              | Forget a global memory (`g1`)            |
| GET, POST   | `/conversations/{id}/memories`                 | Memories visible in a conversation       |
| DELETE      | `/conversations/{id}/memories/{ref}`           | Forget a memory (`g1` or `1`)            |
| POST        | `/conversations/{id}/extract`                  | Propose memories (none become active)    |
| GET         | `/conversations/{id}/suggestions`              | Pending suggestions                      |
| POST        | `/conversations/{id}/suggestions/{ref}/accept` | Accept a suggestion                      |
| POST        | `/conversations/{id}/suggestions/{ref}/reject` | Reject a suggestion                      |
| GET         | `/conversations/{id}/context`                  | Latest turn's context snapshot and diff  |
| GET         | `/conversations/{id}/turns/{n}/context`        | A specific turn's context                |
| PUT, DELETE | `/conversations/{id}/turns/{n}/exclusion`      | Exclude / include a turn                 |

Errors: `404` not found · `400` invalid request · `422` malformed body ·
`502` model unavailable or empty reply. A failed turn saves nothing.

![KAMI API docs in Swagger UI](docs/swagger.png)

## Tests and evals

```bash
pip install -r requirements-dev.txt
pytest -q                        # API tests: temp database, mocked model, no Ollama
python -m evals.run_extraction   # extraction recall against the local model
```

The tests lock in KAMI's guarantees: a failed turn saves nothing, no
suggestion becomes active before it is accepted, memory numbers are
never reused, and an excluded turn leaves the next context.

## Known limitations

- Every active memory is injected on every turn, so a small model may
  work an unrelated memory into its replies. `/context` makes this
  visible; choosing which memories reach the model is later work.
- There is no context budget yet. A long conversation can fill the
  model's context window and its replies get cut off silently;
  `context_usage` shows it, and `/exclude` frees space.
- Extraction misses facts that share a message with a request
  ("I'm a Real Madrid fan, reply in short").
- Exclusion is per turn: a question and its reply go together.
- Duplicates and rejected suggestions are matched exactly, so a
  reworded repeat can get through.
- Starting KAMI and exiting without chatting leaves an empty
  conversation in the menu.
- Replies from before snapshots existed have no recorded context.
- The GUI shows replies as plain text, without Markdown rendering.
- In the GUI, a chat-only memory can't be added until the chat has its
  first message; before that, only global memories can.

## Design principles

Decisions and their reasoning are logged in
[docs/decisions.md](docs/decisions.md), including what was rejected and
why.

The recurring distinction throughout the codebase is between what the
user sees and what the model sees — `list_memories()` vs
`get_active_memories()`, the context segments vs the rendered payload,
a suggestion vs an accepted memory. Keeping those separate is the
point of the project.

A few rules the context layer keeps:

- **One place builds context.** `build_context()` is the only function
  that decides what reaches the model; exclusions are applied there
  and nowhere else.
- **A record, not a rebuild.** `/context` reads what was stored at the
  time, so forgetting or excluding something later never rewrites what
  an old reply actually saw.
- **A turn is saved whole or not at all.** The user message, the reply
  and its snapshot are written in one transaction, and only after a
  non-empty reply.
- **Numbers never shift.** Turn numbers are derived from the full
  history, and memory numbers are stored and never reused, so
  excluding or forgetting something does not renumber anything else.
- **One core, thin interfaces.** The CLI and the API both call
  `service.py`; neither holds turn logic of its own, and the GUI sits
  on the API.
- **The GUI shows the record, not a rebuild.** The context panel reads
  the stored snapshot and its diff from the API; it never recomputes
  context in the browser.
- **One diff, two interfaces.** Changes between turns are classified in
  the backend, so the CLI and the GUI can't disagree about what changed.
- **Controls apply from the next reply.** Forgetting a memory or
  excluding a turn never edits an old snapshot; the effect shows up in
  the next one.

## Roadmap

- [x] **Phase 1 — Foundation** · chat loop against a local model
- [x] **Phase 2 — Conversation System** · persistence and resume
- [x] **Phase 3 — Memory System** · manual memory, user-approved
      extraction, and scope (Milestone 1, `v0.1.0`)
- [x] **Phase 4 — Context Version Control** · per-reply snapshots,
      inspection, changes between turns, and turn exclusion
      (Milestone 2, `v0.2.0`)
- [ ] **Phase 5 — Visual Interface** · API done, GUI in progress
- [ ] **Phase 6 — RAG**
- [ ] **Phase 7 — Tools / Agents**
- [ ] **Phase 8 — Evaluation**
- [ ] **Phase 9 — Productionization**

## Stack

Python · FastAPI · SQLite · Ollama (qwen3.5:4b) · pytest · React ·
TypeScript · Vite · Tailwind · no external services
