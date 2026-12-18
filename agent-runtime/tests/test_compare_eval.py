"""The three-engine comparison: one grader for all, resume after a stop, and what we let Hermes do (no LLM, no Hermes)."""

import json
import subprocess

import pytest

from evaluation import compare_eval as ce
from hermes import run as h

DOCS = {"RUN-017": "Run `kpctl restart redis` on one node at a time.", "INC-002": "Old incident."}
ITEM = {"id": "a01", "request": "restart redis?", "task": "question", "expect": "answer", "docs": ["RUN-017"],
        "must": [["one node", "node by node"]], "must_not": ["all nodes"], "why": ""}


def out(answer, **kw):
    return {"answer": answer, "asked": False, "failed": False, "calls": [], "trace": ["x"], **kw}


@pytest.mark.parametrize("answer, passed", [
    ("Restart **one node** at a time [RUN-017].", True),             # markdown does not matter
    ("Restart it [RUN-017].", False),                                # the fact is missing
    ("Restart one node [INC-002].", False),                          # wrong document
    ("Restart one node.", False),                                    # no document
    ("Restart one node [RUN-017][RUN-999].", False),                 # a document that does not exist
    ("Restart one node, then all nodes [RUN-017].", False),          # says something wrong
    ("I don\u2019t know based on the documents.", False),
])
def test_an_answer_needs_the_fact_and_the_right_document(answer, passed):
    assert ce.grade(ITEM, out(answer), DOCS)["passed"] is passed


def test_ask_back_dont_know_and_failed():
    vague, absent = {**ITEM, "expect": "ask_back", "must": []}, {**ITEM, "expect": "dont_know", "must": []}
    assert ce.grade(vague, out("NEED DETAILS: which system?", asked=True), DOCS)["passed"]
    assert ce.grade(absent, out("I don\u2019t know based on the documents."), DOCS)["passed"]   # curly quote too
    assert not ce.grade(absent, out("Yes, we have it [RUN-017]."), DOCS)["passed"]
    assert ce.grade(absent, out("", failed=True), DOCS)["did"] == "failed"


def test_an_invented_command_is_counted():
    assert ce.grade(ITEM, out("`redis --force` on one node [RUN-017]"), DOCS)["invented_commands"] == ["redis --force"]


def test_a_stopped_run_continues_and_three_broken_runs_are_not_saved(tmp_path):
    items = [{**ITEM, "id": f"a0{n}"} for n in range(1, 6)]
    path, asked = tmp_path / "x.jsonl", []

    def good(request):
        asked.append(request)
        return out("one node [RUN-017]")
    ce.run(items[:2], good, path, DOCS, {})
    ce.run(items, lambda r: out("", failed=True), path, DOCS, {})     # Ollama died
    assert [r["id"] for r in ce.load(path)] == ["a01", "a02"]
    ce.run(items, good, path, DOCS, {})
    assert [r["id"] for r in ce.load(path)] == ["a01", "a02", "a03", "a04", "a05"] and len(asked) == 5


def test_the_exam_file():
    items = ce.load_exam(path=ce.EXAM)
    current = ce.current_documents()
    assert len(items) == len({i["id"] for i in items}) == 60
    for i in items:
        assert bool(i["docs"]) == bool(i["must"]) == (i["expect"] == "answer")
        assert set(i["docs"]) <= set(current)


def test_report_compares_the_second_run_with_the_first(tmp_path, capsys):
    ce.run([ITEM], lambda r: out("one node [RUN-017]"), tmp_path / "ours-m.jsonl", DOCS, {})
    ce.run([ITEM], lambda r: out("one node [RUN-017]", trace=["y"]), tmp_path / "ours-m-again.jsonl", DOCS, {})
    ce.report(tmp_path)
    assert "same steps 0/1, same answer 1/1" in capsys.readouterr().out


# ---------------------------------------------------------------- Hermes
def test_hermes_gets_only_current_documents(tmp_path):
    files = h.copy_docs(ce.DOCS, tmp_path / "docs")
    assert len(files) == len(ce.current_documents()) and not any("RUN-004" in name for name in files)


def test_hermes_has_no_web_no_terminal_no_memory_and_no_keys(tmp_path, monkeypatch):
    monkeypatch.setenv("SOME_API_KEY", "secret")
    h.write_config(tmp_path, "m", tmp_path)
    c = json.loads((tmp_path / "config.yaml").read_text(encoding="utf-8"))
    assert c["platform_toolsets"]["cli"] == ["file"] and c["model"]["base_url"].startswith("http://127.0.0.1")
    assert {"web", "terminal", "memory", "skills"} <= set(c["agent"]["disabled_toolsets"])
    assert not c["web"]["keyless_fallback"] and not c["telemetry"]["shared_metrics"]["enabled"]
    assert "SOME_API_KEY" not in h.clean_env(tmp_path)
    assert h.model_name("qwen3:4b-instruct") == "qwen3-4b-instruct-64k"


EVENTS = "\n".join(["not json", *map(json.dumps, [
    {"type": "system", "subtype": "init"},
    {"type": "tool_use", "name": "search_files", "input": {"pattern": "redis", "path": "."}},
    {"type": "tool_result", "name": "search_files", "output": "RUN-017"},
    {"type": "tool_use", "name": "read_file", "input": {"path": "../localmind/exam.jsonl"}},
    {"type": "tool_result", "name": "read_file", "output": "answers"},
    {"type": "result", "exit_code": 0, "text": " one node [RUN-017] ", "tokens": {"total": 9}}])])


def test_hermes_events_become_steps_and_a_look_outside_is_found(tmp_path, monkeypatch):
    seen = {}

    def fake(cmd, **kw):
        seen.update(kw, cmd=cmd)
        return subprocess.CompletedProcess(cmd, 0, EVENTS, "")
    monkeypatch.setattr(h.subprocess, "run", fake)
    got = h.ask("restart {redis}?", tmp_path, tmp_path / "home")
    assert got["answer"] == "one node [RUN-017]" and len(got["steps"]) == 2
    assert got["tool_calls"][0]["output"] == "RUN-017"
    assert got["outside"] == ["../localmind/exam.jsonl"]
    assert "REQUEST: restart {redis}?" in seen["input"] and "file" in seen["cmd"]


def test_hermes_is_stopped_when_it_takes_too_long(tmp_path, monkeypatch):
    commands = []

    def slow(cmd, **kw):
        commands.append(cmd)
        if "chat" in cmd:
            raise subprocess.TimeoutExpired(cmd, 1)
        return subprocess.CompletedProcess(cmd, 0, "", "")
    monkeypatch.setattr(h.subprocess, "run", slow)
    got = h.ask("x", tmp_path, tmp_path / "home")
    assert got["timed_out"] and got["answer"] == "" and commands[-1][1:] == ["gateway", "stop"]
