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

    