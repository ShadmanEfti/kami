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

def _turns(msgs):
    return [(m["turn"], m["role"]) for m in msgs]

def test_diff_separates_growth_from_exclusion_and_reinclusion(client, conv):
    send(client, conv, "first")
    send(client, conv, "second")
    client.put(f"/conversations/{conv}/turns/1/exclusion")
    send(client, conv, "third")

    d = client.get(f"/conversations/{conv}/context").json()["diff"]
    assert _turns(d["messages_removed"]) == [(1, "user"), (1, "assistant")]
    assert _turns(d["messages_grown"]) == [(2, "assistant"), (3, "user")]
    assert d["messages_restored"] == []
    assert d["expected_growth"] is False

    client.delete(f"/conversations/{conv}/turns/1/exclusion")
    send(client, conv, "fourth")

    d = client.get(f"/conversations/{conv}/context").json()["diff"]
    assert _turns(d["messages_restored"]) == [(1, "user"), (1, "assistant")]
    assert _turns(d["messages_grown"]) == [(3, "assistant"), (4, "user")]
    assert d["messages_removed"] == []

def test_normal_turn_is_expected_growth_only(client, conv):
    send(client, conv, "first")
    send(client, conv, "second")
    d = client.get(f"/conversations/{conv}/context").json()["diff"]
    assert d["expected_growth"] is True
    assert _turns(d["messages_grown"]) == [(1, "assistant"), (2, "user")]
    assert d["messages_restored"] == [] and d["messages_removed"] == []
    assert d["system_change"] is None

def test_first_memory_is_a_memory_change_not_an_instruction_change(client, conv):
    send(client, conv, "first")
    client.post("/memories", json={"content": "User likes tea."})
    send(client, conv, "second")

    d = client.get(f"/conversations/{conv}/context").json()["diff"]
    assert d["system_changed"] is True
    assert d["system_change"] == "memories"
    assert [m["ref"] for m in d["memories_added"]] == ["g1"]

def test_excluded_turns_are_the_stored_record(client, conv):
    send(client, conv, "first")
    send(client, conv, "second")
    client.put(f"/conversations/{conv}/turns/1/exclusion")
    send(client, conv, "third")
    assert client.get(f"/conversations/{conv}/turns/3/context").json()["excluded_turns"] == [1]

    client.delete(f"/conversations/{conv}/turns/1/exclusion")
    send(client, conv, "fourth")
    assert client.get(f"/conversations/{conv}/turns/4/context").json()["excluded_turns"] == []
    # Re-including today doesn't rewrite what [3] was sent.
    assert client.get(f"/conversations/{conv}/turns/3/context").json()["excluded_turns"] == [1]

def test_context_view_exposes_stored_payload_tokens_and_options(client, conv):
    client.post("/memories", json={"content": "User likes tea."})
    send(client, conv, "hi")
    view = client.get(f"/conversations/{conv}/context").json()

    assert view["reply_tokens"] == 2
    assert "num_ctx" in view["options"]
    assert [m["role"] for m in view["payload"]] == ["system", "user"]
    assert "User likes tea." in view["payload"][0]["content"]
    assert view["payload"][1] == {"role": "user", "content": "hi"}

def test_include_restores_turn(client, conv):
    send(client, conv, "first")
    client.put(f"/conversations/{conv}/turns/1/exclusion")
    r = client.delete(f"/conversations/{conv}/turns/1/exclusion").json()
    assert r["changed"] is True

    send(client, conv, "second")
    view = client.get(f"/conversations/{conv}/context").json()
    assert any(m["turn"] == 1 for m in view["messages"])