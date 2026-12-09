from typing import Literal,Optional
from pydantic import BaseModel,Field

class Health(BaseModel):
    status:str
    model:str
    ollama:bool

class ConversationSummary(BaseModel):
    id:int
    created_at:str
    message_count:int
    preview:Optional[str]

class ConversationCreated(BaseModel):
    id:int

class Message(BaseModel):
    turn:int
    role:str
    content:str
    excluded:bool

class SendMessage(BaseModel):
    content:str=Field(min_length=1,max_length=20000)

class TurnResult(BaseModel):
    turn:int
    reply:str
    prompt_tokens:Optional[int]
    reply_tokens:Optional[int]

class Memory(BaseModel):
    ref:str
    scope:str
    content:str
    source:str
    created_at:str

class MemoryContent(BaseModel):
    content:str=Field(min_length=1,max_length=20000)

class NewMemory(MemoryContent):
    scope:Literal["global","conversation"]="global"

class MemoryRef(BaseModel):
    ref:str

class Suggestion(BaseModel):
    ref:str
    content:str
    scope:str="conversation"

class AcceptSuggestion(BaseModel):
    scope:Literal["global","conversation"]="global"

class SnapshotMemory(BaseModel):
    ref: Optional[str]
    content: str

class SnapshotMessage(BaseModel):
    turn: int
    role: str
    content: str

class TokenChange(BaseModel):
    before: Optional[int]
    after: Optional[int]

class ContextDiff(BaseModel):
    previous_turn: int
    tokens: TokenChange
    memories_added: list[SnapshotMemory]
    memories_removed: list[SnapshotMemory]
    messages_added: list[SnapshotMessage]
    # messages_added split: expected growth (previous reply + new question)
    # vs. turns included again.
    messages_grown: list[SnapshotMessage]
    messages_restored: list[SnapshotMessage]
    # Only cause is exclusion.
    messages_removed: list[SnapshotMessage]
    expected_growth: bool
    system_changed: bool
    # "memories": prompt appeared/disappeared with the memory set;
    # "instruction": the instruction text itself changed.
    system_change: Optional[Literal["memories","instruction"]]
    model_changed: bool
    options_changed: bool

class ContextView(BaseModel):
    turn: int
    model: str
    prompt_tokens: Optional[int]
    reply_tokens: Optional[int]
    context_limit: Optional[int]
    context_usage: Optional[float]
    options: dict
    payload_hash: str
    payload: list[dict]
    system_prompt: Optional[str]
    memories: list[SnapshotMemory]
    messages: list[SnapshotMessage]
    # Earlier turns not sent with this reply (excluded at the time).
    excluded_turns: list[int]
    diff: Optional[ContextDiff]

class ExclusionResult(BaseModel):
    turn: int
    excluded: bool
    changed: bool

    