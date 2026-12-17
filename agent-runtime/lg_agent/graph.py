"""Our agent, but LangGraph walks the steps instead of our Engine.

The steps are the SAME handlers (same prompts, search and checks), so a difference comes from the engine only.
"""

from __future__ import annotations

import operator
import os
from typing import Annotated, TypedDict

# LangGraph can send traces to LangSmith, a hosted service. Never: everything stays on this machine.
os.environ["LANGSMITH_TRACING"] = os.environ["LANGCHAIN_TRACING_V2"] = "false"

from langgraph.graph import END, START, StateGraph  # noqa: E402
from langgraph.types import Command  # noqa: E402

from state_machine.engine import Handler  # noqa: E402
from state_machine.handlers import Tools, make_handlers  # noqa: E402
from state_machine.states import ALLOWED, Run, State  # noqa: E402

STOPS = (State.DONE, State.NEEDS_INPUT)    # for now NEEDS_INPUT just ends; waiting comes in step 4


class AgentState(TypedDict):
    request: str
    data: dict                                   # our notebook
    trace: Annotated[list[str], operator.add]    # reducer: new lines are ADDED, not replaced


def target(to: State) -> str:
    return END if to in STOPS else to.value


def node(state: State, work: Handler):
    """Turn one of our handlers into a LangGraph node."""
    def run_node(s: AgentState) -> Command:
        run = Run(s["request"], data=dict(s["data"]), state=state)
        to, reason = work(run)                   # our handler, not changed
        return Command(update={"data": run.data, "trace": [f"{state.value} -> {to.value}: {reason}"]},
                       goto=target(to))
    return run_node


def build(tools: Tools):
    g = StateGraph(AgentState)
    for state, work in make_handlers(tools).items():
        # 'destinations' is only for drawing the graph: LangGraph does not check it (see step 2)
        g.add_node(state.value, node(state, work), destinations=tuple(sorted({target(t) for t in ALLOWED[state]})))
    g.add_edge(START, State.CLASSIFY.value)
    return g.compile()


def first_state(request: str) -> AgentState:
    return {"request": request, "data": {}, "trace": []}
