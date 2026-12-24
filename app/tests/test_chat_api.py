"""The door: the key, the OpenAI shape, the stream. The agent is replaced by a fake, so no model is needed."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api import chat
from app.main import app

GOOD = {"Authorization": "Bearer test-key"}
QUESTION = {"messages": [{"role": "user", "content": "How do I restart Redis?"}]}


@pytest.fixture
def client(monkeypatch):
    """A client, and the list of calls that reached the agent."""
    calls = []

    def fake_work(request, conversation_id=None):
        calls.append((request, conversation_id))
        yield "step", "Searching our documents...\n"
        yield "answer", "Line 1\n"
        yield "answer", "Line 2 é"

    monkeypatch.setattr(chat, "work", fake_work)
    client = TestClient(app)
    client.calls = calls
    return client


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}, {"Authorization": "test-key"}])
def test_no_key_or_wrong_key_never_reaches_the_agent(client, headers):
    assert client.post("/v1/chat/completions", json=QUESTION, headers=headers).status_code == 401
    assert client.get("/v1/models", headers=headers).status_code == 401
    assert client.calls == []


def test_health_needs_no_key(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_app_refuses_to_start_without_a_key():
    env = {**os.environ, "LOCALMIND_API_KEY": ""}
    out = subprocess.run([sys.executable, "-c", "import app.main"], env=env, capture_output=True, text=True,
                         cwd=Path(__file__).resolve().parents[2])
    assert out.returncode != 0 and "LOCALMIND_API_KEY is missing" in out.stderr


def test_normal_answer_has_the_answer_without_the_steps(client):
    body = client.post("/v1/chat/completions", json=QUESTION, headers=GOOD).json()
    assert body["choices"][0]["message"] == {"role": "assistant", "content": "Line 1\nLine 2 é"}


def test_stream_sends_steps_apart_from_the_answer_and_then_done(client):
    out = client.post("/v1/chat/completions", json={**QUESTION, "stream": True}, headers=GOOD)
    assert out.headers["content-type"].startswith("text/event-stream")
    pieces = [p.removeprefix("data: ") for p in out.text.split("\n\n") if p]
    assert pieces[-1] == "[DONE]"
    choices = [json.loads(p)["choices"][0] for p in pieces[:-1]]
    assert [c["delta"] for c in choices] == [{"reasoning_content": "Searching our documents...\n"},
                                             {"content": "Line 1\n"}, {"content": "Line 2 é"}, {}]
    assert choices[-1]["finish_reason"] == "stop"


def test_agent_gets_the_last_message_and_the_conversation_id(client):
    talk = {"messages": [{"role": "user", "content": "payments are failing"},
                         {"role": "assistant", "content": "Which system?"},
                         {"role": "user", "content": "KP-4012"}]}
    client.post("/v1/chat/completions", json=talk, headers={**GOOD, "X-Conversation-Id": "chat-1"})
    assert client.calls == [("KP-4012", "chat-1")]


def test_last_message_must_come_from_the_user(client):
    for messages in ([], [{"role": "assistant", "content": "hi"}]):
        assert client.post("/v1/chat/completions", json={"messages": messages}, headers=GOOD).status_code == 400
    assert client.calls == []
