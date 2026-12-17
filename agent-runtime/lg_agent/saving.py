"""LangGraph's own saving (checkpointer) in our Postgres, in its own schema so it doesn't mix with our tables."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from langgraph.checkpoint.postgres import PostgresSaver


@contextmanager
def postgres_saver(dsn: str, schema: str = "langgraph") -> Iterator[PostgresSaver]:
    with psycopg.connect(dsn, connect_timeout=5) as conn:
        conn.execute(psycopg.sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(psycopg.sql.Identifier(schema)))
    with PostgresSaver.from_conn_string(
            psycopg.conninfo.make_conninfo(dsn, options=f"-csearch_path={schema}")) as saver:
        saver.setup()                                   # creates LangGraph's tables if they are missing
        yield saver


def thread(run_id: str) -> dict:
    """LangGraph calls one saved run a 'thread'."""
    return {"configurable": {"thread_id": run_id}}
