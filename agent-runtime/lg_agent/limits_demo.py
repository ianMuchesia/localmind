"""Break both engines in the same four ways. No LLM, a few seconds.
  ..\\rag-engine\\.venv-lc\\Scripts\\python -m lg_agent.limits_demo
"""

from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "rag-engine"))

from state_machine.engine import Engine  # noqa: E402
from state_machine.states import State  # noqa: E402

from .graph import AgentState, build_graph, first_state  # noqa: E402

S = State
WORK = (S.CLASSIFY, S.PLAN, S.RETRIEVE, S.SEARCH, S.VERIFY, S.SYNTHESIZE)


def goes_to(to: State):
    return lambda run: (to, "demo")


def ours(handlers, **options) -> None:
    run = Engine(handlers, **options).run("x")
    print(f"  ours:              {run.state.value}: {run.trace[-1].reason}")


def langgraph(label: str, handlers, config=None, **options) -> None:
    t = time.perf_counter()
    try:
        every_step = {s: handlers.get(s, goes_to(S.DONE)) for s in WORK}   # compile() wants every step to exist
        out = build_graph(every_step, **options).invoke(first_state("x"), config)
        result = out["trace"][-1]
    except Exception as exc:
        result = f"raises {type(exc).__name__}: {str(exc).splitlines()[0][:110]}"
    print(f"  {label:18} {result}   ({time.perf_counter() - t:.1f} s)")


def main() -> None:
    logging.disable(logging.WARNING)
    print("\n1. A step jumps where it may not: CLASSIFY -> DONE")
    jump = {S.CLASSIFY: goes_to(S.DONE)}
    ours(jump)
    langgraph("LangGraph alone:", jump, rules=False)
    langgraph("+ our rules:", jump)

    print("\n2. Two steps send the run back and forth forever: RETRIEVE <-> VERIFY")
    count = {"n": 0}
    def verify(run):
        count["n"] += 1
        return S.RETRIEVE, "not enough"
    loop = {S.CLASSIFY: goes_to(S.PLAN), S.PLAN: goes_to(S.RETRIEVE), S.RETRIEVE: goes_to(S.VERIFY), S.VERIFY: verify}
    for label, run in [("ours", lambda: ours(loop)),
                       ("alone", lambda: langgraph("LangGraph alone:", loop, rules=False)),
                       ("limit", lambda: langgraph("recursion_limit=25:", loop, {"recursion_limit": 25}, rules=False)),
                       ("rules", lambda: langgraph("+ our rules:", loop))]:
        count["n"] = 0
        run()
        print(f"{'':21}VERIFY ran {count['n']} times")

    print("\n3. A step fails once, then works (Ollama hiccup)")
    def flaky():
        tries = []
        def classify(run):
            tries.append(1)
            if len(tries) == 1:
                raise RuntimeError("Ollama is down")
            return S.NEEDS_INPUT, f"worked on try {len(tries)}"
        return {S.CLASSIFY: classify}
    from langgraph.types import RetryPolicy
    ours(flaky())
    langgraph("LangGraph alone:", flaky(), retry=None)
    langgraph("default retry:", flaky(), retry=RetryPolicy(initial_interval=0.1))
    langgraph("+ our retry rule:", flaky())

    print("\n4. A step takes too long (3 s, limit 1 s)")
    def slow(run):
        time.sleep(3)
        return S.NEEDS_INPUT, "finished late"
    ours({S.CLASSIFY: slow}, timeout_s=1, retries=0)
    langgraph("LangGraph alone:", {S.CLASSIFY: slow})
    from langgraph.graph import START, StateGraph
    try:
        g = StateGraph(AgentState)
        g.add_node("CLASSIFY", lambda s: time.sleep(3), timeout=1)
        g.add_edge(START, "CLASSIFY")
        g.compile().invoke(first_state("x"))
        print("  with timeout=1:    finished")
    except Exception as exc:
        print(f"  with timeout=1:    raises {type(exc).__name__}: {str(exc).splitlines()[0][:150]}")


if __name__ == "__main__":
    main()
