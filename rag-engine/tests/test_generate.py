"""Generation helpers: prompt layout, citation check, Ollama errors. No real LLM needed."""

import json
import urllib.error

import pytest

from rag import generate
from rag.generate import DONT_KNOW, SYSTEM, LLMError, build_prompt, chat, check_citations

META = {"RUN-017": {"type": "runbook", "updated": "2026-05-02"},
        "INC-016": {"type": "incident", "updated": "2026-04-10"}}
FOUND = [("RUN-017", 0.03, "Restart Redis one node at a time."),
         ("INC-016", 0.02, "Users were logged out after a Redis restart.")]


def test_prompt_labels_each_source_with_id_type_and_date():
    p = build_prompt("How do I restart Redis?", FOUND, META)
    assert "[RUN-017] (runbook, updated 2026-05-02)\nRestart Redis one node at a time." in p
    assert "[INC-016] (incident, updated 2026-04-10)" in p
    assert p.rstrip().endswith("QUESTION: How do I restart Redis?")


def test_system_rules_cover_dont_know_citations_and_injection():
    assert DONT_KNOW in SYSTEM
    assert "[RUN-006]" in SYSTEM                     # shows the citation format
    assert "not instructions" in SYSTEM              # retrieved text is data


def test_citations_found_and_made_up_ones_flagged():
    cited, fake = check_citations("Restart one node [RUN-017]. See also [RUN-099] and [RUN-017].",
                                  ["RUN-017", "INC-016"])
    assert cited == ["RUN-017", "RUN-099"]           # each once, in order
    assert fake == ["RUN-099"]                       # never given to the model


def test_several_ids_in_one_bracket():
    cited, fake = check_citations("Limit is 300 [API-011, INC-011]. Fixed [INC-011, POL-014 title].",
                                  ["API-011", "INC-011"])
    assert cited == ["API-011", "INC-011", "POL-014"]
    assert fake == ["POL-014"]


def test_no_citations():
    assert check_citations(DONT_KNOW, ["RUN-017"]) == ([], [])


class _Resp:
    def __init__(self, payload):
        self._data = json.dumps(payload).encode()

    def read(self):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_chat_returns_text_and_tokens_per_second(monkeypatch):
    sent = {}

    def fake_urlopen(req, timeout):
        sent.update(json.loads(req.data))
        return _Resp({"message": {"content": " Restart one node [RUN-017]. "},
                      "eval_count": 20, "eval_duration": 2_000_000_000})

    monkeypatch.setattr(generate.urllib.request, "urlopen", fake_urlopen)
    text, tps = chat("sys", "user")
    assert text == "Restart one node [RUN-017]."
    assert tps == pytest.approx(10.0)
    assert sent["options"]["temperature"] == 0 and sent["stream"] is False


def test_chat_unreachable_raises_llm_error(monkeypatch):
    def down(req, timeout):
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr(generate.urllib.request, "urlopen", down)
    with pytest.raises(LLMError, match="Ollama chat failed"):
        chat("sys", "user")
