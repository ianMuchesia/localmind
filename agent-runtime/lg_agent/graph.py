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
from langgraph.types import Command, RetryPolicy  # noqa: E402

from state_machine.engine import RETRIES, Handler  # noqa: E402
from state_machine.handlers import Tools, make_handlers  # noqa: E402
from state_machine.states import ALLOWED, MAX_VISITS, Run, State  # noqa: E402

STOPS = (State.DONE, State.NEEDS_INPUT)    # for now NEEDS_INPUT just ends; waiting comes in step 4


class AgentState(TypedDict):
    request: str
    data: dict                                   # our notebook
    trace: Annotated[list[str], operator.add]    # reducer: new lines are ADDED, not replaced


def target(to: State) -> str:
    return END if to in STOPS else to.value


def refused(state: State, to: State, trace: list[str]) -> str:
    """OUR rules, because LangGraph follows any goto: only allowed moves, and no step more than MAX_VISITS times."""
    if to not in ALLOWED[state]:
        return f"{state.value} -> {to.value} is not allowed"
    if sum(line.split(":")[0].endswith(f"-> {to.value}") for line in trace) >= MAX_VISITS:
        return f"{to.value} already ran {MAX_VISITS} times"
    return ""


def node(state: State, work: Handler, rules: bool = True):
    """Turn one of our handlers into a LangGraph node. rules=False = LangGraph alone (for the demo)."""
    def run_node(s: AgentState) -> Command:
        run = Run(s["request"], data=dict(s["data"]), state=state)
        to, reason = work(run)                   # our handler, not changed
        if rules and (why := refused(state, to, s["trace"])):
            return Command(update={"trace": [f"{state.value} -> FAILED: refused: {why}"]}, goto=END)
        return Command(update={"data": run.data, "trace": [f"{state.value} -> {to.value}: {reason}"]},
                       goto=target(to))
    return run_node


# Like our engine: 1 retry on any error. LangGraph's default does not retry, and its default RetryPolicy
# skips RuntimeError, which our LLMError ("Ollama is down") is.
RETRY = RetryPolicy(max_attempts=1 + RETRIES, retry_on=Exception, initial_interval=0.1)


def build(tools: Tools, checkpointer=None):
    return build_graph(make_handlers(tools), checkpointer=checkpointer)


def build_graph(handlers: dict[State, Handler], rules: bool = True, retry: RetryPolicy | None = RETRY,
                checkpointer=None):
    g = StateGraph(AgentState)
    for state, work in handlers.items():
        # 'destinations' draws the arrows. LangGraph checks that these steps exist, not that a goto follows them
        g.add_node(state.value, node(state, work, rules), retry_policy=retry,
                   destinations=tuple(sorted({target(t) for t in ALLOWED[state]})))
    g.add_edge(START, State.CLASSIFY.value)
    return g.compile(checkpointer=checkpointer)      # None = keep the run in memory only


def first_state(request: str) -> AgentState:
    return {"request": request, "data": {}, "trace": ["RECEIVED -> CLASSIFY: request received"]}
