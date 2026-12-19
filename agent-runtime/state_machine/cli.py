"""Run requests through the agent with the REAL tools: Ollama (qwen2.5:3b) + our Phase 3 RAG.

Run from agent-runtime/ (Ollama running, rag-engine/data has the embeddings):
  python -m state_machine.cli "How do I restart Redis safely?"
"""


from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "rag-engine"))   # reuse the Phase 3 code

from rag.embeddings import embed  # noqa: E402
from rag.generate import RAG, chat  # noqa: E402
from rag.embed_corpus import load_embeddings  # noqa: E402
from rag.parent import whole_documents  # noqa: E402

from .engine import Engine  # noqa: E402
from .handlers import Found, Tools, WebSearchDown, make_handlers  # noqa: E402
from .states import MAX_VISITS, Run, State, TransitionError  # noqa: E402
from .store import FileStore, Store  # noqa: E402

RUNS = Path(__file__).resolve().parents[1] / "runs"   # one file per run (not in git: it holds user requests)
STEP_TIMEOUT_S = 300.0   # CPU: a report can take 1-2 min; the Ollama call itself gives up at 300 s




def web_search(request: str) -> tuple[Found, dict[str, str]]:
    """Our Phase 5 web search (SearXNG). Loaded only when a run really needs the web."""
    folder = str(Path(__file__).resolve().parents[2] / "search-engine")
    if folder not in sys.path:
        sys.path.append(folder)
    from search_adapter.search import SearchError
    from web_tool import web_search as search_the_web
    try:
        return search_the_web(request)
    except SearchError as exc:
        raise WebSearchDown(str(exc)) from exc


def real_tools(vague_check: str = "extract", web: bool = False) -> Tools:
    """web=False by default: the evaluations must give the same result every time, and the web changes every day."""
    rag = RAG()                                       # loads chunks + vectors once
    chunks = load_embeddings("recursive")[1]          # every piece, to complete a runbook

    def retrieve(request: str) -> tuple[float, list[tuple[str, float, str]]]:
        q = embed([request], "query")[0]
        top = float((rag.current_vectors @ q).max())  # best cosine over all current chunks
        return top, rag.search(request, q, rag.k)     # hybrid top 5, current docs only

    def llm_json(system: str, user: str, schema: dict) -> dict:
        return json.loads(chat(system, user, fmt=schema)[0])     # Ollama forces the shape

    return Tools(llm=lambda system, user: chat(system, user)[0], retrieve=retrieve,
                 llm_json=llm_json if vague_check == "extract" else None,
                 whole_docs=lambda found: whole_documents(found, chunks),
                 search=web_search if web else None)



class LiveStore:
    """Any store, but it also prints each save, so you can watch the run."""

    def __init__(self, store: Store) -> None:
        self.store = store
        self.load = store.load

    def save(self, run: Run) -> None:
        self.store.save(run)
        print(f"  saved run {run.run_id}   next: {run.state.value}", flush=True)


def open_store(kind: str) -> Store:
    if kind == "file":
        return FileStore(RUNS)
    from rag.pg_store import DSN

    from .postgres_store import PostgresStore
    return PostgresStore(DSN)


def print_run(run: Run, seconds: float) -> None:
    start = datetime.fromisoformat(run.trace[0].at)
    for s in run.trace:
        t = (datetime.fromisoformat(s.at) - start).total_seconds()
        print(f"{t:6.1f} s  {s.from_state.value:>10} -> {s.to_state.value:<10} {s.reason}")
    print(f"\nrun {run.run_id}: {run.state.value} in {seconds:.1f} s")
    if not run.data.get("grounded", True):
        print("WARNING: this answer cites no valid source - do not trust it")
    if "ask_back" in run.data:
        print("\nAGENT ASKS: " + run.data["ask_back"])
        if run.visits(State.CLASSIFY) < MAX_VISITS:
            print(f'To answer:  --resume {run.run_id} --reply "your details"')
        else:
            print("This run was asked too many times. Please start a new one with all the details.")
    if "answer" in run.data:
        print("\n" + run.data["answer"])
    if "hint" in run.data:
        print(run.data["hint"])
        
        
        

def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="agent")
    p.add_argument("requests", nargs="*", help="one or more requests, each in quotes")
    p.add_argument("--resume", metavar="RUN_ID", help="continue a saved run after a crash")
    p.add_argument("--reply", metavar="TEXT", help="answer the agent's question (with --resume)")
    p.add_argument("--no-web", action="store_true", help="use only our own documents")
    p.add_argument("--store", choices=["postgres", "file"], default="postgres", help="where runs are saved")
    args = p.parse_args(argv)
    if bool(args.requests) == bool(args.resume):
        p.error("give a request, or --resume RUN_ID")
    if args.reply is not None and not args.resume:
        p.error("--reply needs --resume RUN_ID")
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")   # shows retries
    import psycopg
    try:
        store = open_store(args.store)
    except psycopg.OperationalError:
        print("cannot reach Postgres. Start it: docker start localmind-pg   (or use --store file)", file=sys.stderr)
        return 1
    engine = Engine(make_handlers(real_tools(web=not args.no_web)), timeout_s=STEP_TIMEOUT_S, store=LiveStore(store))
    if args.resume:
        t = time.perf_counter()
        try:
            run = engine.resume(args.resume) if args.reply is None else engine.reply(args.resume, args.reply)
        except (KeyError, ValueError, TransitionError) as exc:
            print(f"cannot continue: {exc}", file=sys.stderr)
            return 1
        print_run(run, time.perf_counter() - t)
        return 0
    for request in args.requests:
        print(f"\n=== {request}")
        t = time.perf_counter()
        run = engine.run(request)
        print_run(run, time.perf_counter() - t)
    return 0




if __name__ == "__main__":
    raise SystemExit(main())








