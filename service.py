import db
from config import MODEL,THINK,OLLAMA_OPTIONS
from context import build_context, render, diff_snapshots, turn_numbers
from errors import NotFound,InvalidRequest,ModelUnavailable,EmptyReply,ServiceError
from extractor import extract_candidates,ExtractionError
from llm import call_model,stream_model
from memory import get_active_memories,list_pending,list_rejected,add_candidate


def require_conversation(conversation_id):
    if not db.conversation_exists(conversation_id):
        raise NotFound(f"No conversation {conversation_id}.")

def _prepare(conversation_id,text):
    """Validate, then build what the model will see. Shared by both send paths."""
    require_conversation(conversation_id)
    if not text or not text.strip():
        raise InvalidRequest("Message is empty.")
    ctx=build_context(conversation_id,text)
    return ctx,render(ctx)

def _save_turn(conversation_id,text,ctx,payload,reply,prompt_tokens,reply_tokens):
    """Save the turn and its context snapshot in one transaction; return the turn number."""
    db.add_turn(conversation_id,text,reply,snapshot={
        "system_prompt":ctx["system"] if ctx["memories"] else None,
        "memories":ctx["memories"],
        "messages":ctx["messages"],
        "payload":payload,
        "model":MODEL,
        "prompt_tokens":prompt_tokens,
        "reply_tokens":reply_tokens,
        "options":{"think":THINK,**OLLAMA_OPTIONS},
    })
    return db.count_turns(conversation_id)

def send_message(conversation_id,text):
    ctx,payload=_prepare(conversation_id,text)
    data=call_model(payload)

    reply=data.get("message",{}).get("content","")
    if not reply.strip():
        raise EmptyReply("Got an empty reply from the model. Nothing was save; try again.")

    prompt_tokens=data.get("prompt_eval_count")
    reply_tokens=data.get("eval_count")
    turn=_save_turn(conversation_id,text,ctx,payload,reply,prompt_tokens,reply_tokens)

    return {
        "turn":turn,
        "reply":reply,
        "prompt_tokens":prompt_tokens,
        "reply_tokens":reply_tokens,
    }

def stream_message(conversation_id,text):
    """Validate now, so NotFound/InvalidRequest raise before any streaming starts,
    then return a generator of (event, data): token..., then done or error.
    The turn is saved only after the stream completes."""
    ctx,payload=_prepare(conversation_id,text)

    def events():
        chunks,counts=[],None
        try:
            for kind,value in stream_model(payload):
                if kind=="token":
                    chunks.append(value)
                    yield "token",{"text":value}
                elif kind=="final":
                    counts=value
            reply="".join(chunks)
            if not reply.strip():
                raise EmptyReply("Got an empty reply from the model. Nothing was saved; try again.")
            if counts is None:
                raise ModelUnavailable("Model stream ended early. Nothing was saved; try again.")
            turn=_save_turn(conversation_id,text,ctx,payload,reply,
                            counts["prompt_tokens"],counts["reply_tokens"])
        except ServiceError as e:
            yield "error",{"type":type(e).__name__,"message":str(e)}
            return
        yield "done",{"turn":turn,**counts}

    return events()

def _reply_id(conversation_id,turn):
    reply_id=db.get_reply_id(conversation_id,turn)
    if reply_id is None:
        raise NotFound(f"No turn [{turn}] is in this conversation.")
    return reply_id

def get_turn_context(conversation_id,turn=None):
    require_conversation(conversation_id)
    if turn is None:
        turn=db.count_turns(conversation_id)
        if turn==0:
            raise NotFound("No reply yet in this conversation.")

    snapshot=db.get_snapshot(_reply_id(conversation_id,turn))
    if snapshot is None:
        raise NotFound(f"No context recorded for [{turn}] (before snapshot existed).")

    previous=None
    if turn>1:
        previous=db.get_snapshot(_reply_id(conversation_id,turn-1))

    return {
        "turn":turn,
        "snapshot":snapshot,
        "previous":previous,
        "diff":diff_snapshots(previous,snapshot) if previous else None,
    }

def extract_memories(conversation_id):
    require_conversation(conversation_id)
    history=build_context(conversation_id)["messages"]
    user_messages=[m["content"] for m in history if m["role"]=="user"]
    if not user_messages:
        raise InvalidRequest("Nothing to extract yet. Say something first.")

    existing=[m["content"] for m in get_active_memories(conversation_id)]
    existing+=[c["content"] for c in list_pending(conversation_id)]

    try:
        found=extract_candidates(user_messages,existing,list_rejected())
    except ExtractionError as e:
        raise ModelUnavailable(f"Extraction failed: {e}") from e

    return [{"ref":add_candidate(text,conversation_id),"content":text} for text in found]

def set_exclusion(conversation_id,turn,excluded):
    require_conversation(conversation_id)
    reply_id=_reply_id(conversation_id,turn)
    return db.exclude_turn(reply_id) if excluded else db.include_turn(reply_id)

def get_history(conversation_id):
    require_conversation(conversation_id)
    excluded=db.get_excluded_reply_ids(conversation_id)
    history,pending,turn=[],[],0

    for m in db.get_messages(conversation_id):
        if m["role"]=="user":
            pending.append(m["content"])
            continue
        turn+=1
        is_excluded=m["id"] in excluded
        for text in pending:
            history.append({"turn":turn,"role":"user","content":text,"excluded":is_excluded})
        history.append({"turn":turn,"role":"assistant","content":m["content"],"excluded":is_excluded})
        pending=[]

    for text in pending:
        history.append({"turn":turn+1,"role":"user","content":text,"excluded":False})
    return history

def get_context_view(conversation_id, turn=None):
    ctx = get_turn_context(conversation_id, turn)
    numbers = turn_numbers(conversation_id)
    snap = ctx["snapshot"]

    def mem(m):
        return {"ref": m.get("ref"), "content": m["content"]}

    def msg(m):
        return {"turn": numbers[m["id"]], "role": m["role"], "content": m["content"]}

    tokens = snap.get("prompt_tokens")
    limit = snap["options"].get("num_ctx")

    # Earlier turns absent from the stored messages were excluded when this
    # reply was made (build_context() drops nothing else). Read from the
    # snapshot, not today's exclusions, so it stays the record of that time.
    sent = {numbers[m["id"]] for m in snap["messages"]}
    excluded = [t for t in range(1, ctx["turn"]) if t not in sent]

    view = {
        "turn": ctx["turn"],
        "model": snap["model"],
        "prompt_tokens": tokens,
        "reply_tokens": snap.get("reply_tokens"),
        "context_limit": limit,
        "context_usage": round(tokens / limit, 3) if tokens and limit else None,
        "options": snap["options"],
        "payload_hash": snap["payload_hash"],
        "payload": snap["payload"],
        "system_prompt": snap["system_prompt"],
        "memories": [mem(m) for m in snap["memories"]],
        "messages": [msg(m) for m in snap["messages"]],
        "excluded_turns": excluded,
        "diff": None,
    }

    d = ctx["diff"]
    if d:
        view["diff"] = {
            "previous_turn": ctx["turn"] - 1,
            "tokens": {"before": d["tokens"][0], "after": d["tokens"][1]},
            "memories_added": [mem(m) for m in d["memories_added"]],
            "memories_removed": [mem(m) for m in d["memories_removed"]],
            "messages_added": [msg(m) for m in d["messages_added"]],
            "messages_grown": [msg(m) for m in d["messages_grown"]],
            "messages_restored": [msg(m) for m in d["messages_restored"]],
            "messages_removed": [msg(m) for m in d["messages_removed"]],
            "expected_growth": d["expected_growth"],
            "system_changed": d["system_changed"],
            "system_change": d["system_change"],
            "model_changed": d["model"][0] != d["model"][1],
            "options_changed": d["options_changed"],
        }
    return view