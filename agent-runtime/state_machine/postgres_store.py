"""Save runs in Postgres: the same save/load as FileStore, so the engine does not change.

agent_runs  = one row per run: where it is NOW.
agent_steps = one row per move, only added: the history.
PRIMARY KEY (run_id, step): if the same run is continued twice (a double click), only the first save of a step wins.
"""

from __future__ import annotations

from datetime import datetime

import psycopg
from psycopg.types.json import Jsonb

from .states import Run, State, Step
from .store import AlreadySaved

TABLES = """
CREATE TABLE IF NOT EXISTS agent_runs (
    run_id     text PRIMARY KEY,
    request    text NOT NULL,
    state      text NOT NULL,
    data       jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS agent_steps (
    run_id     text NOT NULL REFERENCES agent_runs,
    step       int  NOT NULL,
    from_state text NOT NULL,
    to_state   text NOT NULL,
    reason     text NOT NULL,
    at         timestamptz NOT NULL,
    PRIMARY KEY (run_id, step)
);
"""


class PostgresStore:
    def __init__(self, dsn: str) -> None:
        self.dsn = dsn
        with self._connect() as conn:
            conn.execute(TABLES)

    def _connect(self) -> psycopg.Connection:
        """'with' on a connection = one transaction: all saved at the end, or nothing if there was an error."""
        return psycopg.connect(self.dsn, connect_timeout=5)

    def save(self, run: Run) -> None:
        last = run.trace[-1]
        try:
            with self._connect() as conn:
                conn.execute(
                    """INSERT INTO agent_runs (run_id, request, state, data) VALUES (%s, %s, %s, %s)
                       ON CONFLICT (run_id) DO UPDATE
                       SET request = EXCLUDED.request, state = EXCLUDED.state, data = EXCLUDED.data, updated_at = now()""",
                    (run.run_id, run.request, run.state.value, Jsonb(run.data)))
                conn.execute(
                    "INSERT INTO agent_steps VALUES (%s, %s, %s, %s, %s, %s)",
                    (run.run_id, len(run.trace), last.from_state.value, last.to_state.value, last.reason,
                     datetime.fromisoformat(last.at)))
        except psycopg.errors.UniqueViolation as exc:
            raise AlreadySaved(f"run {run.run_id}: step {len(run.trace)} was already saved") from exc

    def load(self, run_id: str) -> Run:
        with self._connect() as conn:
            # REPEATABLE READ: both SELECTs see the same moment, even if another server saves in between
            conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
            row = conn.execute("SELECT request, state, data FROM agent_runs WHERE run_id = %s", (run_id,)).fetchone()
            if row is None:
                raise KeyError(f"no run {run_id}")
            steps = conn.execute("SELECT from_state, to_state, reason, at FROM agent_steps "
                                 "WHERE run_id = %s ORDER BY step", (run_id,)).fetchall()
        trace = [Step(State(a), State(b), reason, at.isoformat(timespec="milliseconds")) for a, b, reason, at in steps]
        return Run(row[0], run_id, State(row[1]), trace, row[2])
