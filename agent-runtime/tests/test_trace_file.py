"""The trace file: every prompt and reply of a real agent run is saved, uncut (fake tools, no LLM)."""

import pytest

from evaluation.trace_file import record, to_markdown
from state_machine.engine import Engine
from state_machine.handlers import Tools, make_handlers

REPORT = {"summary": {"text": "It is broken.", "sources": ["INC-004"]},
          "likely_cause": {"text": "Small buffer.", "sources": ["INC-004"]},
          "next_steps": [{"text": "Restore 16 KB.", "sources": ["INC-004"]}]}


def fake_json(system, user, schema):
    if "summary" in schema["properties"]:
        return REPORT
    return {"system": "ingress", "error": "502", "symptom": None, "scope": None}


def test_every_call_is_saved_in_full():
    long_text = "x" * 5000 + " END-OF-SOURCE"
    tools = Tools(llm=lambda s, u: "investigation", llm_json=fake_json,
                  retrieve=lambda q: (0.9, [("INC-004", 0.9, long_text)]))
    calls = []
    run = Engine(make_handlers(record(tools, calls))).run("ingress gives 502")
    assert run.state.value == "DONE"
    assert len(calls) == 3                                   # classify, extract, report
    assert calls[0]["user"] == "ingress gives 502" and calls[0]["reply"] == "investigation"
    assert calls[2]["reply"] == REPORT
    md = to_markdown([{"id": "b07", "passed": True, "request": run.request, "expect": "answer", "docs": ["INC-004"],
                       "trace": ["RECEIVED -> CLASSIFY: x"], "calls": calls, "answer": run.data["answer"]}])
    assert "# b07 - grader: PASS" in md and "END-OF-SOURCE" in md and run.data["answer"] in md


def test_a_failed_call_is_saved_too():
    def broken(system, user):
        raise RuntimeError("Ollama is down")
    calls = []
    tools = record(Tools(llm=broken, retrieve=lambda q: (0.0, [])), calls)
    with pytest.raises(RuntimeError):
        tools.llm("rules", "hello")
    assert calls[0]["user"] == "hello" and "Ollama is down" in calls[0]["error"]


def test_the_eval_command_writes_the_json_and_the_traces(monkeypatch, tmp_path):
    from evaluation import agent_eval
    from state_machine import cli
    tools = Tools(llm=lambda s, u: "investigation", llm_json=fake_json,
                  retrieve=lambda q: (0.9, [("INC-004", 0.9, "buffer 16 KB")]))
    monkeypatch.setattr(cli, "real_tools", lambda: tools)
    monkeypatch.setattr(agent_eval, "HERE", tmp_path / "evaluation")
    monkeypatch.setattr(agent_eval, "RESULTS", tmp_path)
    exam = agent_eval.Path(__file__).parents[1] / "evaluation" / "requests_e2e.jsonl"
    assert agent_eval.main(["--exam", str(exam), "--only", "b07", "--label", "t"]) == 0
    md = next(tmp_path.glob("agent-*-traces.md")).read_text(encoding="utf-8")
    assert "# b07" in md and "buffer 16 KB" in md and md.count("raw reply") == 3
