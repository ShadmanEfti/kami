from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, Response
from fastapi.responses import JSONResponse
import db
import llm
import service
from config import MODEL
from errors import ServiceError,NotFound,InvalidRequest,ModelUnavailable,EmptyReply
from memory import (
    add_memory, list_memories, deactivate_memory,
    list_pending, accept_candidate, reject_candidate,
)
from schemas import (
    Health, ConversationSummary, ConversationCreated, Message, SendMessage, TurnResult,
    Memory, MemoryContent, NewMemory, MemoryRef, Suggestion, AcceptSuggestion,ContextView,ExclusionResult,
)


STATUS={
    NotFound:404,
    InvalidRequest:400,
    ModelUnavailable:502,
    EmptyReply:502,
}

@asynccontextmanager
async def lifespan(app):
    db.init_db()
    yield

app=FastAPI(title="KAMI API",version="0.3.0-dev",lifespan=lifespan)

def conversation(conversation_id):
    """Resolve the path's conversation, or 404."""
    service.require_conversation(conversation_id)
    return conversation_id

@app.exception_handler(ServiceError)
async def service_error(request,exc):
    return JSONResponse(status_code=STATUS.get(type(exc),500),content={"detail":str(exc)})

@app.get("/health",response_model=Health)
def health():
    ok=llm.ping()
    return Health(status="ok" if ok else "degraded",model=MODEL,ollama=ok)

@app.get("/conversations",response_model=list[ConversationSummary])
def list_conversations(limit:int=20):
    return db.list_conversations(limit)

@app.post("/conversations",response_model=ConversationCreated,status_code=201)
def create_conversation():
    return ConversationCreated(id=db.create_conversation())

@app.get("/conversations/{conversation_id}/messages",response_model=list[Message])
def get_messages(conversation_id:int):
    return service.get_history(conversation_id)

@app.post("/conversations/{conversation_id}/messages",response_model=TurnResult)
def send_message(conversation_id:int,body:SendMessage):
    return service.send_message(conversation_id,body.content)

# ---- Global memories ----

@app.get("/memories", response_model=list[Memory])
def list_global_memories():
    return list_memories(None)

@app.post("/memories", response_model=MemoryRef, status_code=201)
def add_global_memory(body: MemoryContent):
    return MemoryRef(ref=add_memory(body.content))

@app.delete("/memories/{ref}", status_code=204)
def forget_global_memory(ref: str):
    if not deactivate_memory(ref, None):
        raise NotFound(f"No active memory {ref}.")
    return Response(status_code=204)

# ---- Memories visible in a conversation ----

@app.get("/conversations/{conversation_id}/memories", response_model=list[Memory])
def list_conversation_memories(cid: int = Depends(conversation)):
    return list_memories(cid)

@app.post("/conversations/{conversation_id}/memories", response_model=MemoryRef, status_code=201)
def add_conversation_memory(body: NewMemory, cid: int = Depends(conversation)):
    target = cid if body.scope == "conversation" else None
    return MemoryRef(ref=add_memory(body.content, conversation_id=target))

@app.delete("/conversations/{conversation_id}/memories/{ref}", status_code=204)
def forget_conversation_memory(ref: str, cid: int = Depends(conversation)):
    if not deactivate_memory(ref, cid):
        raise NotFound(f"No active memory {ref}.")
    return Response(status_code=204)

# ---- Suggestions (propose, then approve) ----

@app.post("/conversations/{conversation_id}/extract", response_model=list[Suggestion])
def extract(cid: int = Depends(conversation)):
    return service.extract_memories(cid)

@app.get("/conversations/{conversation_id}/suggestions", response_model=list[Suggestion])
def list_suggestions(cid: int = Depends(conversation)):
    return list_pending(cid)

@app.post("/conversations/{conversation_id}/suggestions/{ref}/accept", response_model=MemoryRef)
def accept_suggestion(ref: str, body: AcceptSuggestion, cid: int = Depends(conversation)):
    saved = accept_candidate(ref, cid, body.scope)
    if saved is None:
        raise NotFound(f"No pending suggestion {ref}.")
    return MemoryRef(ref=saved)

@app.post("/conversations/{conversation_id}/suggestions/{ref}/reject", status_code=204)
def reject_suggestion(ref: str, cid: int = Depends(conversation)):
    if not reject_candidate(ref, cid):
        raise NotFound(f"No pending suggestion {ref}.")
    return Response(status_code=204)

# ---- Context inspection ----

@app.get("/conversations/{conversation_id}/context", response_model=ContextView)
def latest_context(cid: int = Depends(conversation)):
    return service.get_context_view(cid)

@app.get("/conversations/{conversation_id}/turns/{turn}/context", response_model=ContextView)
def turn_context(turn: int, cid: int = Depends(conversation)):
    return service.get_context_view(cid, turn)

# ---- Turn exclusion ----

@app.put("/conversations/{conversation_id}/turns/{turn}/exclusion", response_model=ExclusionResult)
def exclude_turn(turn: int, cid: int = Depends(conversation)):
    changed = service.set_exclusion(cid, turn, True)
    return ExclusionResult(turn=turn, excluded=True, changed=changed)

@app.delete("/conversations/{conversation_id}/turns/{turn}/exclusion", response_model=ExclusionResult)
def include_turn(turn: int, cid: int = Depends(conversation)):
    changed = service.set_exclusion(cid, turn, False)
    return ExclusionResult(turn=turn, excluded=False, changed=changed)