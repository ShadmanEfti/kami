import db
from memory import get_active_memories

SYSTEM_INSTRUCTION="You are a helpful assistant."

def build_context(conversation_id,pending_user_message=None):
    memories=[{"id":m["id"],"ref":m["ref"],"content":m["content"]}
              for m in get_active_memories(conversation_id)]
    
    excluded=db.get_excluded_reply_ids(conversation_id)
    messages=[]
    for m in db.get_messages(conversation_id):
        if m["role"]=="assistant" and m["id"] in excluded:
            while messages and messages[-1]["role"]=="user":
                messages.pop()
            continue
        messages.append(m)
        
    if pending_user_message is not None:
        messages=messages+[{"id":None,"role":"user","content":pending_user_message}]
    return {"system":SYSTEM_INSTRUCTION,"memories":memories,"messages":messages}

def render(ctx):
    history=[{"role":m["role"],"content":m["content"]} for m in ctx["messages"]]
    if not ctx["memories"]:
        return history
    facts="\n".join(f"- {m['content']}" for m in ctx["memories"])
    system=f"{ctx['system']}\n\nKnown facts about the user:\n{facts}"
    return [{"role":"system","content":system}]+history

def _one_line(text,width=80):
    text=" ".join(text.split())
    return text if len(text)<=width else text[:width-1]+"..."

def _system_change(old,new):
    """None, "memories" or "instruction".

    The stored system prompt is the instruction when memories were sent and
    None when none were, so it appears/disappears with the memory set. That
    case is "memories"; only a different instruction text is "instruction"."""
    before,after=old["system_prompt"],new["system_prompt"]
    if before==after:
        return None
    if (before is None)!=(after is None) and bool(old["memories"])!=bool(new["memories"]):
        return "memories"
    return "instruction"

def diff_snapshots(old,new):
    old_mem={m["id"]:m for m in old["memories"]}
    new_mem={m["id"]:m for m in new["memories"]}
    old_msg={m["id"]:m for m in old["messages"]}
    new_msg={m["id"]:m for m in new["messages"]}

    added=[m for i,m in new_msg.items() if i not in old_msg]
    # build_context() filters history only by exclusion, so a removed message
    # always means its turn was excluded.
    removed=[m for i,m in old_msg.items() if i not in new_msg]

    # Expected growth: the previous turn's own reply plus the new question.
    # Any other added message is a turn that was included again.
    expected={old.get("reply_message_id")}
    if new["messages"] and new["messages"][-1]["role"]=="user":
        expected.add(new["messages"][-1]["id"])
    grown=[m for m in added if m["id"] in expected]
    restored=[m for m in added if m["id"] not in expected]

    return {
        "memories_added":  [m for i,m in new_mem.items() if i not in old_mem],
        "memories_removed":[m for i,m in old_mem.items() if i not in new_mem],
        "messages_added":  added,
        "messages_grown":  grown,
        "messages_restored":restored,
        "messages_removed":removed,
        "expected_growth": not restored and not removed,
        "system_changed":  old["system_prompt"]!=new["system_prompt"],
        "system_change":   _system_change(old,new),
        "model":           (old["model"],new["model"]),
        "options_changed": old["options"]!=new["options"],
        "tokens":          (old.get("prompt_tokens"),new.get("prompt_tokens"))
    }

def turn_numbers(conversation_id):
    numbers, pending, k = {}, [], 0
    for m in db.get_messages(conversation_id):
        if m["role"] == "user":
            pending.append(m["id"])
            continue
        k += 1
        numbers[m["id"]] = k
        for uid in pending:
            numbers[uid] = k
        pending = []
    for uid in pending:
        numbers[uid] = k + 1
    return numbers

def turn_labels(conversation_id):
    nums = turn_numbers(conversation_id)
    return {
        m["id"]: f"[{nums[m['id']]}] {'You' if m['role'] == 'user' else 'Assistant'}"
        for m in db.get_messages(conversation_id)
    }

def format_snapshot(snap,turn,labels):
    tokens=snap.get("prompt_tokens")
    limit=snap["options"].get("num_ctx")
    if tokens is None:
        size="tokens not recorded"
    elif limit:
        size=f"{tokens:,} / {limit:,} tokens"
    else:
        size=f"{tokens:,} tokens"
    lines=[f"Context for [{turn}] · {snap['model']} · {size} · hash {snap['payload_hash'][:8]}",""]

    lines.append("-- System prompt --")
    lines.append(snap["system_prompt"] or "(none sent)")
    lines.append("")

    lines.append(f"-- Memories ({len(snap['memories'])}) --")
    if not snap["memories"]:
        lines.append("(none)")
    for m in snap["memories"]:
        ref=m.get("ref",f"#{m['id']}")
        lines.append(f" [{ref}] {_one_line(m['content'])}")
    lines.append("")

    lines.append(f"-- Messages ({len(snap['messages'])}) --")
    for m in snap["messages"]:
        lines.append(f" {labels[m['id']]+':':<15}{_one_line(m['content'])}")

    return "\n".join(lines)+"\n"

def format_changes(diff,labels,prev_turn):
    lines=[f"-- Changed since [{prev_turn}] --"]

    before,after=diff["tokens"]
    if before is not None and after is not None:
        lines.append(f" tokens    {before:,} -> {after:,} ({after-before:+,})")

    for m in diff["memories_added"]:
        lines.append(f" memory    + [{m.get('ref',f'#{m['id']}')}]  {_one_line(m['content'])}")
    for m in diff["memories_removed"]:
        lines.append(f" memory    - [{m.get('ref',f'#{m['id']}')}]  {_one_line(m['content'])}")

    grown=diff["messages_grown"]
    if grown:
        names=", ".join(labels[m["id"]] for m in grown)
        lines.append(f" messages  +{len(grown)} (normal growth: {names})")
    for m in diff["messages_restored"]:
        lines.append(f" messages  + {labels[m['id']]}: {_one_line(m['content'])} (included again)")

    for m in diff["messages_removed"]:
        lines.append(f" messages  - {labels[m['id']]}: {_one_line(m['content'])} (excluded)")

    if diff["system_change"]=="instruction":
        lines.append(" system instruction changed")
    if diff["model"][0]!=diff["model"][1]:
        lines.append(f" model    {diff['model'][0]} -> {diff['model'][1]}")
    if diff["options_changed"]:
        lines.append(" options changed")

    return "\n".join(lines)+"\n"
    