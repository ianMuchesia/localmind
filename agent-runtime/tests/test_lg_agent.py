"""LangGraph and our Engine must walk the same path and give the same answer (same handlers, fake LLM)."""

import pytest

pytest.importorskip("langgraph.graph")   # only in rag-engine/.venv-lc

from lg_agent.graph import build, first_state
from state_machine.engine import Engine
from state_machine.handlers import Tools, make_handlers

DOCS = [("RUN-017", 0.9, "Restart one node at a time.")]
PART = {"text": "Redis is down.", "sources": ["RUN-017"]}


def tools(task: str, cosine: float) -> Tools:
    def llm_json(system, user, schema):
        if "summary" in schema["properties"]:
            return {"summary": PART, "likely_cause": PART, "next_steps": [PART]}
        return {"system": "Redis", "error": "KP-5030", "symptom": None, "scope": None} if "KP-5030" in user else {}
    return Tools(llm=lambda s, u: task if "ONE word" in s else "Restart one node [RUN-017].",
                 retrieve=lambda q: (cosine, DOCS), llm_json=llm_json)


@pytest.mark.parametrize("task, request_text, cosine, last", [
    ("question", "How do I restart Redis?", 0.8, "DONE"),
    ("question", "Do you have dark mode?", 0.5, "DONE"),             # gate: I don't know
    ("investigation", "Redis gives KP-5030", 0.8, "DONE"),
    ("investigation", "payments are failing", 0.8, "NEEDS_INPUT"),   # vague
])
def test_same_path_and_same_answer_as_our_engine(task, request_text, cosine, last):
    ours = Engine(make_handlers(tools(task, cosine))).run(request_text)
    theirs = build(tools(task, cosine)).invoke(first_state(request_text))
    assert theirs["trace"] == [f"{s.from_state.value} -> {s.to_state.value}: {s.reason}" for s in ours.trace[1:]]
    assert theirs["data"] == ours.data and ours.state.value == last
