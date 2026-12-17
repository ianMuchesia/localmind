"""Ask the LangGraph version. Run from agent-runtime/ with the LangChain venv:
  ..\\rag-engine\\.venv-lc\\Scripts\\python -m lg_agent.cli "How do I restart Redis safely?"
  ..\\rag-engine\\.venv-lc\\Scripts\\python -m lg_agent.cli --draw
"""

from __future__ import annotations

import argparse
import time

from state_machine.cli import real_tools
from state_machine.handlers import Tools

from .graph import build, first_state


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="lg_agent")
    p.add_argument("request", nargs="?")
    p.add_argument("--draw", action="store_true", help="print the graph as a Mermaid diagram (no LLM)")
    args = p.parse_args(argv)
    if args.draw:
        print(build(Tools(llm=None, retrieve=None)).get_graph().draw_mermaid())
        return 0
    if not args.request:
        p.error("give a request, or --draw")
    app, t, state = build(real_tools()), time.perf_counter(), first_state(args.request)
    for mode, value in app.stream(state, stream_mode=["updates", "values"]):   # updates = after each node
        if mode == "updates":
            for update in value.values():
                print(f"{time.perf_counter() - t:6.1f} s  {update['trace'][0]}", flush=True)
        else:
            state = value                                                      # values = the whole state so far
    data = state["data"]
    print("\n" + (data.get("answer") or "AGENT ASKS: " + data["ask_back"]))
    if "hint" in data:
        print(data["hint"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
