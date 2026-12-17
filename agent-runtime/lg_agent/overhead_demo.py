"""How much time does the engine itself cost? Same five fake steps (no LLM), median per run. Needs localmind-pg.
  ..\\rag-engine\\.venv-lc\\Scripts\\python -m lg_agent.overhead_demo
"""

from __future__ import annotations

import statistics
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "rag-engine"))

import psycopg  # noqa: E402

from rag.pg_store import DSN  # noqa: E402
from state_machine.engine import Engine  # noqa: E402
from state_machine.postgres_store import PostgresStore  # noqa: E402
from state_machine.states import State as S  # noqa: E402

from .graph import build_graph, first_state  # noqa: E402
from .saving import postgres_saver, thread  # noqa: E402

TEXT = "x" * 4000   # about the size of the documents we keep in the notebook


def step(to: S):
    def work(run):
        run.data[to.value] = TEXT
        return to, "ok"
    return work


STEPS = {S.CLASSIFY: step(S.PLAN), S.PLAN: step(S.RETRIEVE), S.RETRIEVE: step(S.VERIFY), S.SEARCH: step(S.VERIFY),
         S.VERIFY: step(S.SYNTHESIZE), S.SYNTHESIZE: step(S.DONE)}


def median_ms(run, n: int) -> str:
    run()                                              # warm-up, not counted
    times = []
    for _ in range(n):
        t = time.perf_counter()
        run()
        times.append((time.perf_counter() - t) * 1000)
    return f"{statistics.median(times):7.1f} ms   (min {min(times):.1f}, max {max(times):.1f}, n={n})"


def main() -> None:
    schema = f"demo_{uuid.uuid4().hex[:8]}"            # own schema, removed at the end
    admin = psycopg.connect(DSN, connect_timeout=5, autocommit=True)
    admin.execute(f"CREATE SCHEMA {schema}")
    try:
        ours = Engine(STEPS)
        graph = build_graph(STEPS)
        print("memory only   ours      ", median_ms(lambda: ours.run("x"), 200))
        print("memory only   LangGraph ", median_ms(lambda: graph.invoke(first_state("x")), 200))
        store = PostgresStore(psycopg.conninfo.make_conninfo(DSN, options=f"-csearch_path={schema}"))
        saved = Engine(STEPS, store=store)
        print("Postgres      ours      ", median_ms(lambda: saved.run("x"), 30), " new connection for every save")
        with postgres_saver(DSN, schema) as saver:
            app = build_graph(STEPS, checkpointer=saver)
            print("Postgres      LangGraph ", median_ms(
                lambda: app.invoke(first_state("x"), thread(uuid.uuid4().hex), durability="sync"), 30),
                " one connection, kept open")
    finally:
        admin.execute(f"DROP SCHEMA {schema} CASCADE")
        admin.close()


if __name__ == "__main__":
    main()
