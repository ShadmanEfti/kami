import db
import llm
import service
from config import MODEL
import json
from fastapi.responses import JSONResponse, StreamingResponse
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, Response
from errors import ServiceError, NotFound, InvalidRequest, ModelUnavailable, EmptyReply
from memory import (
    add_memory, list_memories, deactivate_memory,
    list_pending, accept_candidate, reject_candidate,
)
from schemas import (
    Health, ConversationSummary, ConversationCreated, Message, SendMessage, TurnResult,
    Memory, MemoryContent, NewMemory, MemoryRef, Suggestion, AcceptSuggestion,
    ContextView, ExclusionResult,
)

STATUS = {
    NotFound: 404,
    InvalidRequest: 400,
    ModelUnavailable: 502,
    EmptyReply: 502,
}

TAGS = [
    {"name": "Health", "description": "API and model status."},
    {"name": "Conversations", "description": "Create conversations, send messages, read history."},
    {"name": "Memories", "description": "Global and conversation-scoped memories."},
    {"name": "Suggestions", "description": "Propose memories from a conversation, then accept or reject."},
    {"name": "Context", "description": "Inspect what reached the model, and exclude turns from it."},
]


@asynccontextmanager
async def lifespan(app):
    db.init_db()
    yield

app = FastAPI(title="KAMI API", version="0.3.0-dev", lifespan=lifespan, openapi_tags=TAGS)

def conversation(conversation_id: int) -> int:
    """Resolve the path's conversation, or 404."""
    service.require_conversation(conversation_id)
    return conversation_id

@app.exception_handler(ServiceError)
async def service_error(request, exc):
    return JSONResponse(status_code=STATUS.get(type(exc), 500), content={"detail": str(exc)})

def sse(events):
    """Format (event, data) pairs as Server-Sent Events."""
    for name, data in events:
        yield f"event: {name}\ndata: {json.dumps(data)}\n\n"

# ---- Health ----

@app.get("/health", response_model=Health, tags=["Health"])
def health():
    ok = llm.ping()
    return Health(status="ok" if ok else "degraded", model=MODEL, ollama=ok)

# ---- Conversations ----

@app.get("/conversations", response_model=list[ConversationSummary], tags=["Conversations"])
def list_conversations(limit: int = 20):
    return db.list_conversations(limit)

@app.post("/conversations", response_model=ConversationCreated, status_code=201, tags=["Conversations"])
def create_conversation():
    return ConversationCreated(id=db.create_conversation())

@app.get("/conversations/{conversation_id}/messages", response_model=list[Message], tags=["Conversations"])
def get_messages(conversation_id: int):
    return service.get_history(conversation_id)

@app.post("/conversations/{conversation_id}/messages", response_model=TurnResult, tags=["Conversations"])
def send_message(conversation_id: int, body: SendMessage):
    return service.send_message(conversation_id, body.content)

@app.post(
    "/conversations/{conversation_id}/messages/stream",
    response_class=StreamingResponse,
    tags=["Conversations"],
    description=(
        "Send a message and stream the reply as Server-Sent Events. Events: "
        "`token` {text}, `done` {turn, prompt_tokens, reply_tokens}, "
        "`error` {type, message}. The turn is saved only after `done`; after an "
        "`error` nothing is saved. An unknown conversation (404) or blank text "
        "(400) is returned as a normal error before streaming starts."
    ),
)
def stream_message(conversation_id: int, body: SendMessage):
    events = service.stream_message(conversation_id, body.content)
    return StreamingResponse(
        sse(events),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )

# ---- Memories ----

@app.get("/memories", response_model=list[Memory], tags=["Memories"])
def list_global_memories():
    return list_memories(None)

@app.post("/memories", response_model=MemoryRef, status_code=201, tags=["Memories"])
def add_global_memory(body: MemoryContent):
    return MemoryRef(ref=add_memory(body.content))

@app.delete("/memories/{ref}", status_code=204, tags=["Memories"])
def forget_global_memory(ref: str):
    if not deactivate_memory(ref, None):
        raise NotFound(f"No active memory {ref}.")
    return Response(status_code=204)

@app.get("/conversations/{conversation_id}/memories", response_model=list[Memory], tags=["Memories"])
def list_conversation_memories(cid: int = Depends(conversation)):
    return list_memories(cid)

@app.post("/conversations/{conversation_id}/memories", response_model=MemoryRef, status_code=201, tags=["Memories"])
def add_conversation_memory(body: NewMemory, cid: int = Depends(conversation)):
    target = cid if body.scope == "conversation" else None
    return MemoryRef(ref=add_memory(body.content, conversation_id=target))

@app.delete("/conversations/{conversation_id}/memories/{ref}", status_code=204, tags=["Memories"])
def forget_conversation_memory(ref: str, cid: int = Depends(conversation)):
    if not deactivate_memory(ref, cid):
        raise NotFound(f"No active memory {ref}.")
    return Response(status_code=204)

# ---- Suggestions (propose, then approve) ----

@app.post("/conversations/{conversation_id}/extract", response_model=list[Suggestion], tags=["Suggestions"])
def extract(cid: int = Depends(conversation)):
    return service.extract_memories(cid)

@app.get("/conversations/{conversation_id}/suggestions", response_model=list[Suggestion], tags=["Suggestions"])
def list_suggestions(cid: int = Depends(conversation)):
    return list_pending(cid)

@app.post("/conversations/{conversation_id}/suggestions/{ref}/accept", response_model=MemoryRef, tags=["Suggestions"])
def accept_suggestion(ref: str, body: AcceptSuggestion, cid: int = Depends(conversation)):
    saved = accept_candidate(ref, cid, body.scope)
    if saved is None:
        raise NotFound(f"No pending suggestion {ref}.")
    return MemoryRef(ref=saved)

@app.post("/conversations/{conversation_id}/suggestions/{ref}/reject", status_code=204, tags=["Suggestions"])
def reject_suggestion(ref: str, cid: int = Depends(conversation)):
    if not reject_candidate(ref, cid):
        raise NotFound(f"No pending suggestion {ref}.")
    return Response(status_code=204)

# ---- Context inspection and turn exclusion ----

@app.get("/conversations/{conversation_id}/context", response_model=ContextView, tags=["Context"])
def latest_context(cid: int = Depends(conversation)):
    return service.get_context_view(cid)


@app.get("/conversations/{conversation_id}/turns/{turn}/context", response_model=ContextView, tags=["Context"])
def turn_context(turn: int, cid: int = Depends(conversation)):
    return service.get_context_view(cid, turn)

@app.put("/conversations/{conversation_id}/turns/{turn}/exclusion", response_model=ExclusionResult, tags=["Context"])
def exclude_turn(turn: int, cid: int = Depends(conversation)):
    changed = service.set_exclusion(cid, turn, True)
    return ExclusionResult(turn=turn, excluded=True, changed=changed)

@app.delete("/conversations/{conversation_id}/turns/{turn}/exclusion", response_model=ExclusionResult, tags=["Context"])
def include_turn(turn: int, cid: int = Depends(conversation)):
    changed = service.set_exclusion(cid, turn, False)
    return ExclusionResult(turn=turn, excluded=False, changed=changed)