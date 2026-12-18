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
    assert theirs["trace"] == [f"{s.from_state.value} -> {s.to_state.value}: {s.reason}" for s in ours.trace]
    assert theirs["data"] == ours.data and ours.state.value == last


def steps(**changed):
    """All six steps; each goes to DONE unless changed."""
    from state_machine.states import State
    work = (State.CLASSIFY, State.PLAN, State.RETRIEVE, State.SEARCH, State.VERIFY, State.SYNTHESIZE)
    return {s: changed.get(s.value, lambda run: (State.DONE, "demo")) for s in work}


def test_langgraph_follows_a_forbidden_move_unless_we_check():
    from lg_agent.graph import build_graph
    alone = build_graph(steps(), rules=False).invoke(first_state("x"))
    checked = build_graph(steps()).invoke(first_state("x"))
    assert alone["trace"][-1] == "CLASSIFY -> DONE: demo"                       # passed
    assert "refused: CLASSIFY -> DONE is not allowed" in checked["trace"][-1]


def test_our_visit_limit_stops_an_endless_loop():
    from lg_agent.graph import build_graph
    from state_machine.states import State
    loop = steps(CLASSIFY=lambda r: (State.PLAN, "x"), PLAN=lambda r: (State.RETRIEVE, "x"),
                 RETRIEVE=lambda r: (State.VERIFY, "x"), VERIFY=lambda r: (State.RETRIEVE, "again"))
    trace = build_graph(loop).invoke(first_state("x"))["trace"]
    assert trace[-1] == "VERIFY -> FAILED: refused: RETRIEVE already ran 3 times"


def test_a_failed_step_is_retried_once_like_ours():
    from lg_agent.graph import build_graph
    from state_machine.states import State
    tries = []
    def flaky(run):
        tries.append(1)
        if len(tries) == 1:
            raise RuntimeError("Ollama is down")
        return State.NEEDS_INPUT, "worked"
    assert build_graph(steps(CLASSIFY=flaky)).invoke(first_state("x"))["trace"][-1].endswith("worked")
    with pytest.raises(RuntimeError):
        tries.clear()
        build_graph(steps(CLASSIFY=flaky), retry=None).invoke(first_state("x"))


def test_a_step_that_names_an_unknown_step():
    """LangGraph alone: does it complain when a node points to a step that does not exist?"""
    from langgraph.graph import END, START, StateGraph
    from langgraph.types import Command
    from lg_agent.graph import AgentState
    g = StateGraph(AgentState)
    g.add_node("CLASSIFY", lambda s: Command(update={"trace": ["to FLY"]}, goto="FLY"))
    g.add_edge(START, "CLASSIFY")
    out = g.compile().invoke(first_state("x"))
    assert out["trace"][-1] == "to FLY"      # no error: the run just ends, as if it was finished


def test_a_forbidden_tool_fails_in_both():
    """SEARCH without permission: our handler refuses, so both engines stop with an error."""
    from lg_agent.graph import build_graph
    from state_machine.states import State
    def search(run):
        raise PermissionError("SEARCH is not allowed for this task")
    flow = steps(CLASSIFY=lambda r: (State.PLAN, "x"), PLAN=lambda r: (State.SEARCH, "x"), SEARCH=search)
    ours = Engine(flow).run("x")
    assert ours.state == State.FAILED and "PermissionError" in ours.trace[-1].reason
    with pytest.raises(PermissionError):
        build_graph(flow).invoke(first_state("x"))


def test_the_comparison_sees_the_same_from_both_engines(monkeypatch):
    from evaluation import compare_eval as ce
    from state_machine import cli
    for task, text in (("question", "Restart Redis?"), ("investigation", "payments are failing")):
        monkeypatch.setattr(cli, "real_tools", lambda t=task: tools(t, 0.8))
        assert ce.ours()(text) == ce.langgraph()(text)
