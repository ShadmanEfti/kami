from contextlib import asynccontextmanager
from fastapi import FastAPI
import db
import llm
from config import MODEL
from schemas import Health


@asynccontextmanager
async def lifespan(app):
    db.init_db()
    yield

app=FastAPI(title="KAMI API",version="0.3.0-dev",lifespan=lifespan)

@app.get("/health",response_model=Health)
def health():
    ok=llm.ping()
    return Health(status="ok" if ok else "degraded",model=MODEL,ollama=ok)

