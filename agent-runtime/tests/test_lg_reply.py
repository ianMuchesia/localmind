"""LangGraph's interrupt(): ask, wait, continue. Memory checkpointer, fake steps."""

import pytest

pytest.importorskip("langgraph.graph")
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from lg_agent.graph import AgentState, build_graph, first_state
from state_machine.states import State
from test_lg_agent import steps


def thread(run_id):
    return {"configurable": {"thread_id": run_id}}


def agent(seen, saver):
    def classify(run):
        seen.append(run.request)
        if "KP-" in run.request:
            return State.PLAN, "specific"
        run.data["ask_back"] = "Which system?"
        return State.NEEDS_INPUT, "vague"
    done = lambda run: (State.DONE, "report")   # noqa: E731
    return build_graph(steps(CLASSIFY=classify, PLAN=lambda r: (State.RETRIEVE, "x"), RETRIEVE=lambda r: (State.VERIFY, "x"),
                             VERIFY=lambda r: (State.SYNTHESIZE, "x"), SYNTHESIZE=done), checkpointer=saver)


def test_it_asks_waits_and_continues_the_same_run():
    seen, saver, config = [], InMemorySaver(), thread("a")
    out = agent(seen, saver).invoke(first_state("payments are failing"), config)
    assert out["__interrupt__"][0].value == "Which system?"
    app = agent(seen, saver)                                                  # a new graph = days later
    assert app.get_state(config).next == ("NEEDS_INPUT",)
    out = app.invoke(Command(resume="KP-4012 on callback-receiver"), config)
    assert seen == ["payments are failing", "payments are failing\nKP-4012 on callback-receiver"]
    assert out["trace"][-1] == "SYNTHESIZE -> DONE: report" and "ask_back" not in out["data"]


def test_at_most_two_replies_like_ours():
    seen, config = [], thread("b")
    app = agent(seen, InMemorySaver())
    app.invoke(first_state("payments are failing"), config)
    app.invoke(Command(resume="it is just broken"), config)
    out = app.invoke(Command(resume="please hurry"), config)
    assert len(seen) == 3 and "CLASSIFY already ran 3 times" in out["trace"][-1]
    assert app.get_state(config).next == ()                                   # ended, it does not ask again


def test_the_trap_code_before_interrupt_runs_again():
    llm_calls = []
    def classify(s):
        llm_calls.append("qwen")                                              # an LLM call before the question
        text = interrupt("Which system?")
        return Command(update={"trace": [text]}, goto=END)
    g = StateGraph(AgentState)
    g.add_node("CLASSIFY", classify)
    g.add_edge(START, "CLASSIFY")
    app = g.compile(checkpointer=InMemorySaver())
    app.invoke(first_state("x"), thread("c"))
    app.invoke(Command(resume="KP-4012"), thread("c"))
    assert llm_calls == ["qwen", "qwen"]                                      # paid twice


def test_a_reply_to_a_finished_run_gives_no_error():
    seen, config = [], thread("d")
    app = agent(seen, InMemorySaver())
    before = app.invoke(first_state("KP-4012 errors"), config)
    after = app.invoke(Command(resume="more"), config)
    assert after["trace"] == before["trace"] and len(seen) == 1               # ignored silently: the CLI must check
