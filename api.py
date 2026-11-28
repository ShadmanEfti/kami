from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.responses import JSONResponse
import db
import llm
import service
from config import MODEL
from errors import ServiceError,NotFound,InvalidRequest,ModelUnavailable,EmptyReply
from schemas import (
    Health,ConversationSummary,ConversationCreated,Message,SendMessage,TurnResult,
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