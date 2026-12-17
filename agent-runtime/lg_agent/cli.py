"""Ask the LangGraph version. Run from agent-runtime/ with the LangChain venv (needs: docker start localmind-pg):
  ..\\rag-engine\\.venv-lc\\Scripts\\python -m lg_agent.cli "How do I restart Redis safely?"
  ..\\rag-engine\\.venv-lc\\Scripts\\python -m lg_agent.cli --resume RUN_ID [--reply "your details"]
  ..\\rag-engine\\.venv-lc\\Scripts\\python -m lg_agent.cli --draw
"""

from __future__ import annotations

import argparse
import sys
import time
import uuid

import psycopg
from langgraph.types import Command

from state_machine.cli import real_tools   # also puts rag-engine on the path
from state_machine.handlers import Tools

from .graph import build, first_state
from .saving import postgres_saver, thread


WAITING = "NEEDS_INPUT"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="lg_agent")
    p.add_argument("request", nargs="?")
    p.add_argument("--resume", metavar="RUN_ID", help="continue a saved run after a crash")
    p.add_argument("--reply", metavar="TEXT", help="answer the agent's question (with --resume)")
    p.add_argument("--draw", action="store_true", help="print the graph as a Mermaid diagram (no LLM)")
    args = p.parse_args(argv)
    if args.draw:
        print(build(Tools(llm=None, retrieve=None)).get_graph().draw_mermaid())
        return 0
    if bool(args.request) == bool(args.resume):
        p.error("give a request, or --resume RUN_ID")
    if args.reply is not None and not (args.resume and args.reply.strip()):
        p.error("--reply needs --resume RUN_ID and some text")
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
        if args.reply and saved.next != (WAITING,):           # LangGraph itself does not complain, see the tests
            print(f"run {run_id} is not waiting for a reply", file=sys.stderr)
            return 1
        print(f"run {run_id} continues at: {saved.next or 'finished'}")
    else:
        print(f"run {run_id}")
    t = time.perf_counter()
    # None = no new input, continue from the last checkpoint.
    # durability="sync" = save BEFORE the next step starts, like our engine (the default saves in the background)
    start = first_state(args.request) if args.request else Command(resume=args.reply) if args.reply else None
    for value in app.stream(start, config, stream_mode="updates", durability="sync"):
        if "__interrupt__" in value:                           # the agent asked and stopped
            continue
        for update in value.values():
            print(f"{time.perf_counter() - t:6.1f} s  {update['trace'][0]}", flush=True)
    end = app.get_state(config)
    data = end.values["data"]
    if end.next == (WAITING,):
        print(f'\nAGENT ASKS: {data["ask_back"]}\nTo answer:  --resume {run_id} --reply "your details"')
        return 0
    print("\n" + data.get("answer", "This run stopped: " + end.values["trace"][-1]))
    if "hint" in data:
        print(data["hint"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
