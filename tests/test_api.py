import llm
import service
from tests.conftest import send
from errors import ModelUnavailable


# ---- Health ----

def test_health_degraded_when_model_offline(client, monkeypatch):
    monkeypatch.setattr(llm, "ping", lambda: False)
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "degraded"

# ---- Chat ----

def test_send_message_and_read_history(client, conv):
    r = send(client, conv, "hi")
    assert r.status_code == 200
    assert r.json()["turn"] == 1

    history = client.get(f"/conversations/{conv}/messages").json()
    assert [(m["turn"], m["role"]) for m in history] == [(1, "user"), (1, "assistant")]
    assert "id" not in history[0] 

def test_unknown_conversation_is_404(client):
    assert client.get("/conversations/9999/messages").status_code == 404

def test_empty_and_whitespace_messages_rejected(client, conv):
    assert send(client, conv, "").status_code == 422     
    assert send(client, conv, "   ").status_code == 400  

def test_model_down_is_502_and_saves_nothing(client, conv, monkeypatch):
    def down(payload):
        raise ModelUnavailable("model offline")
    monkeypatch.setattr(service, "call_model", down)

    assert send(client, conv).status_code == 502
    assert client.get(f"/conversations/{conv}/messages").json() == []

def test_empty_reply_is_502_and_saves_nothing(client, conv, monkeypatch):
    monkeypatch.setattr(service, "call_model", lambda p: {"message": {"content": "  "}})
    assert send(client, conv).status_code == 502
    assert client.get(f"/conversations/{conv}/messages").json() == []

# ---- Memories ----

def test_memory_numbers_are_never_reused(client):
    assert client.post("/memories", json={"content": "a"}).json()["ref"] == "g1"
    assert client.delete("/memories/g1").status_code == 204
    assert client.post("/memories", json={"content": "b"}).json()["ref"] == "g2"
    assert client.delete("/memories/g1").status_code == 404  

def test_conversation_memories_number_separately(client, conv):
    client.post("/memories", json={"content": "global"})
    r = client.post(f"/conversations/{conv}/memories",
                    json={"content": "local", "scope": "conversation"})
    assert r.json()["ref"] == "1"

    refs = [m["ref"] for m in client.get(f"/conversations/{conv}/memories").json()]
    assert refs == ["g1", "1"]

def test_plain_number_on_global_route_is_400(client):
    assert client.delete("/memories/3").status_code == 400
    assert client.delete("/memories/abc").status_code == 400

# ---- Suggestions ----

def test_extract_accept_reject(client, conv, monkeypatch):
    monkeypatch.setattr(service, "extract_candidates",
                        lambda *a, **k: ["User likes tea.", "User likes chess."])
    send(client, conv, "I like tea and chess")

    found = client.post(f"/conversations/{conv}/extract").json()
    assert [s["ref"] for s in found] == ["1", "2"]

    assert client.get("/memories").json() == []

    r = client.post(f"/conversations/{conv}/suggestions/1/accept", json={"scope": "global"})
    assert r.json()["ref"] == "g1"
    assert client.post(f"/conversations/{conv}/suggestions/2/reject").status_code == 204

    assert client.get(f"/conversations/{conv}/suggestions").json() == []
    assert [m["content"] for m in client.get("/memories").json()] == ["User likes tea."]
    assert client.post(f"/conversations/{conv}/suggestions/1/accept",
                       json={"scope": "global"}).status_code == 404


def test_extract_with_no_messages_is_400(client, conv):
    assert client.post(f"/conversations/{conv}/extract").status_code == 400


# ---- Context and exclusion ----

def test_context_first_turn_has_no_diff(client, conv):
    send(client, conv)
    view = client.get(f"/conversations/{conv}/context").json()
    assert view["turn"] == 1
    assert view["diff"] is None
    assert view["context_usage"] is not None or view["context_limit"] is None

def test_context_with_no_replies_is_404(client, conv):
    assert client.get(f"/conversations/{conv}/context").status_code == 404

def test_excluded_turn_leaves_next_context(client, conv):
    send(client, conv, "first")
    send(client, conv, "second")

    r = client.put(f"/conversations/{conv}/turns/1/exclusion").json()
    assert r == {"turn": 1, "excluded": True, "changed": True}
    assert client.put(f"/conversations/{conv}/turns/1/exclusion").json()["changed"] is False

    send(client, conv, "third")
    view = client.get(f"/conversations/{conv}/context").json()

    assert all(m["turn"] != 1 for m in view["messages"])
    assert any(m["turn"] == 1 for m in view["diff"]["messages_removed"])

def test_include_restores_turn(client, conv):
    send(client, conv, "first")
    client.put(f"/conversations/{conv}/turns/1/exclusion")
    r = client.delete(f"/conversations/{conv}/turns/1/exclusion").json()
    assert r["changed"] is True

    send(client, conv, "second")
    view = client.get(f"/conversations/{conv}/context").json()
    assert any(m["turn"] == 1 for m in view["messages"])