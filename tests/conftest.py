import api
import db
import service
import pytest
from fastapi.testclient import TestClient


FAKE_REPLY = {"message": {"content": "ok"}, "prompt_eval_count": 10, "eval_count": 2}

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(service, "call_model", lambda payload: FAKE_REPLY)
    with TestClient(api.app) as c:  
        yield c

@pytest.fixture
def conv(client):
    return client.post("/conversations").json()["id"]

def send(client, conv, text="hello"):
    return client.post(f"/conversations/{conv}/messages", json={"content": text})