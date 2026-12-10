import json

import service
from errors import ModelUnavailable


def fake_stream(*tokens, counts=(10, 3)):
    def stream(payload):
        for t in tokens:
            yield "token", t
        yield "final", {"prompt_tokens": counts[0], "reply_tokens": counts[1]}
    return stream


def stream(client, conv, text="hello"):
    return client.post(f"/conversations/{conv}/messages/stream", json={"content": text})


def events(response):
    """Parse an SSE body into [(event, data), ...]."""
    out = []
    for block in response.text.strip().split("\n\n"):
        name, data = block.split("\n")
        out.append((name.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
    return out


def history(client, conv):
    return client.get(f"/conversations/{conv}/messages").json()


def test_tokens_in_order_then_done_and_turn_saved(client, conv, monkeypatch):
    monkeypatch.setattr(service, "stream_model", fake_stream("Hel", "lo", "!"))
    r = stream(client, conv, "hi")

    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    assert events(r) == [
        ("token", {"text": "Hel"}),
        ("token", {"text": "lo"}),
        ("token", {"text": "!"}),
        ("done", {"turn": 1, "prompt_tokens": 10, "reply_tokens": 3}),
    ]

    assert [(m["role"], m["content"]) for m in history(client, conv)] == [
        ("user", "hi"), ("assistant", "Hello!"),
    ]
    view = client.get(f"/conversations/{conv}/context").json()
    assert view["turn"] == 1
    assert view["prompt_tokens"] == 10


def test_empty_reply_is_error_and_saves_nothing(client, conv, monkeypatch):
    monkeypatch.setattr(service, "stream_model", fake_stream("  ", "\n"))
    evs = events(stream(client, conv))

    assert evs[-1][0] == "error"
    assert evs[-1][1]["type"] == "EmptyReply"
    assert all(name != "done" for name, _ in evs)
    assert history(client, conv) == []


def test_model_failure_mid_stream_is_error_and_saves_nothing(client, conv, monkeypatch):
    def breaks(payload):
        yield "token", "partial"
        raise ModelUnavailable("connection dropped")
    monkeypatch.setattr(service, "stream_model", breaks)
    evs = events(stream(client, conv))

    assert evs == [
        ("token", {"text": "partial"}),
        ("error", {"type": "ModelUnavailable", "message": "connection dropped"}),
    ]
    assert history(client, conv) == []
    assert client.get(f"/conversations/{conv}/context").status_code == 404


def test_stream_without_final_record_saves_nothing(client, conv, monkeypatch):
    monkeypatch.setattr(service, "stream_model", lambda p: iter([("token", "hi")]))
    evs = events(stream(client, conv))

    assert evs[-1][0] == "error"
    assert history(client, conv) == []


def test_unknown_conversation_is_404(client):
    assert stream(client, 9999).status_code == 404


def test_blank_text_is_400_and_empty_string_is_422(client, conv):
    assert stream(client, conv, "   ").status_code == 400
    assert stream(client, conv, "").status_code == 422
    assert history(client, conv) == []


def test_second_streamed_turn_sees_the_first(client, conv, monkeypatch):
    seen = []

    def spy(payload):
        seen.append(payload)
        yield "token", "ok"
        yield "final", {"prompt_tokens": 1, "reply_tokens": 1}
    monkeypatch.setattr(service, "stream_model", spy)

    stream(client, conv, "first")
    r = stream(client, conv, "second")

    assert events(r)[-1] == ("done", {"turn": 2, "prompt_tokens": 1, "reply_tokens": 1})
    contents = [m["content"] for m in seen[1]]
    assert contents == ["first", "ok", "second"]
