"""chat() through LiteLLM: what we send, and what happens when it refuses. No real gateway needed."""
import io
import json
import urllib.error

import pytest

from rag import generate


@pytest.fixture
def sent(monkeypatch):
    calls = []

    def fake_urlopen(req, timeout):
        calls.append((req.full_url, dict(req.header_items()), json.loads(req.data)))
        return io.BytesIO(json.dumps({"choices": [{"message": {"content": " hi "}}]}).encode())

    monkeypatch.setattr(generate, "GATEWAY", "http://gateway:4000")
    monkeypatch.setattr(generate, "GATEWAY_KEY", "k")
    monkeypatch.setattr(generate.urllib.request, "urlopen", fake_urlopen)
    return calls


def test_goes_to_the_gateway_with_the_key_and_the_alias(sent):
    assert generate.chat("rules", "question") == ("hi", 0.0)
    url, headers, body = sent[0]
    assert url == "http://gateway:4000/v1/chat/completions" and headers["Authorization"] == "Bearer k"
    assert body["model"] == generate.GATEWAY_MODEL and body["temperature"] == 0
    assert [m["role"] for m in body["messages"]] == ["system", "user"] and "response_format" not in body


def test_a_forced_shape_is_sent_as_response_format(sent):
    generate.chat("rules", "question", fmt={"type": "object"})
    assert sent[0][2]["response_format"]["json_schema"]["schema"] == {"type": "object"}


def test_a_refused_key_is_an_llm_error_not_a_quiet_ollama_call(sent, monkeypatch):
    urls = []

    def refuse(req, timeout):
        urls.append(req.full_url)
        raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, None)

    monkeypatch.setattr(generate.urllib.request, "urlopen", refuse)
    with pytest.raises(generate.LLMError, match="401"):
        generate.chat("rules", "question")
    assert urls == ["http://gateway:4000/v1/chat/completions"]


def test_without_the_setting_it_still_calls_ollama(monkeypatch):
    urls = []

    def fake_urlopen(req, timeout):
        urls.append(req.full_url)
        raise urllib.error.URLError("stop here")

    monkeypatch.setattr(generate, "GATEWAY", "")
    monkeypatch.setattr(generate.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(generate.LLMError):
        generate.chat("rules", "question")
    assert urls == [f"{generate.OLLAMA}/api/chat"]
