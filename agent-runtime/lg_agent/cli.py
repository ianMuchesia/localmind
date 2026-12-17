"""Ask the LangGraph version. Run from agent-runtime/ with the LangChain venv (needs: docker start localmind-pg):
  ..\\rag-engine\\.venv-lc\\Scripts\\python -m lg_agent.cli "How do I restart Redis safely?"
  ..\\rag-engine\\.venv-lc\\Scripts\\python -m lg_agent.cli --resume RUN_ID
  ..\\rag-engine\\.venv-lc\\Scripts\\python -m lg_agent.cli --draw
"""

from __future__ import annotations

import argparse
import sys
import time
import uuid

import psycopg

from state_machine.cli import real_tools   # also puts rag-engine on the path
from state_machine.handlers import Tools

from .graph import build, first_state
from .saving import postgres_saver, thread


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="lg_agent")
    p.add_argument("request", nargs="?")
    p.add_argument("--resume", metavar="RUN_ID", help="continue a saved run after a crash")
    p.add_argument("--draw", action="store_true", help="print the graph as a Mermaid diagram (no LLM)")
    args = p.parse_args(argv)
    if args.draw:
        print(build(Tools(llm=None, retrieve=None)).get_graph().draw_mermaid())
        return 0
    if bool(args.request) == bool(args.resume):
        p.error("give a request, or --resume RUN_ID")
    from rag.pg_store import DSN
    try:
        with postgres_saver(DSN) as saver:
            return run(saver, args)
    except psycopg.OperationalError:
        print("cannot reach Postgres. Start it: docker start localmind-pg", file=sys.stderr)
        return 1


def run(saver, args) -> int:
    run_id = args.resume or uuid.uuid4().hex[:12]
    app, config = build(real_tools(), saver), thread(run_id)
    if args.resume:
        saved = app.get_state(config)
        if not saved.values:
            print(f"no run {run_id}", file=sys.stderr)
            return 1
        print(f"run {run_id} continues at: {saved.next or 'finished'}")
    else:
        print(f"run {run_id}")
    t = time.perf_counter()
    # None = no new input, continue from the last checkpoint.
    # durability="sync" = save BEFORE the next step starts, like our engine (the default saves in the background)
    start = None if args.resume else first_state(args.request)
    for value in app.stream(start, config, stream_mode="updates", durability="sync"):
        for update in value.values():
            print(f"{time.perf_counter() - t:6.1f} s  {update['trace'][0]}", flush=True)
    data = app.get_state(config).values["data"]
    print("\n" + (data.get("answer") or "AGENT ASKS: " + data["ask_back"]))
    if "hint" in data:
        print(data["hint"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
