"""PostgresStore against the real local Postgres (skipped if it is not running). Uses its own schema, removed after."""

import uuid

import psycopg
import pytest

from rag.pg_store import DSN
from state_machine.engine import Engine
from state_machine.postgres_store import PostgresStore
from state_machine.states import State
from state_machine.store import AlreadySaved
from test_store import Crash, handlers


@pytest.fixture
def store():
    try:
        admin = psycopg.connect(DSN, connect_timeout=2, autocommit=True)
    except psycopg.OperationalError:
        pytest.skip("Postgres is not running")
    schema = f"test_{uuid.uuid4().hex[:8]}"
    admin.execute(f"CREATE SCHEMA {schema}")
    try:
        yield PostgresStore(psycopg.conninfo.make_conninfo(DSN, options=f"-csearch_path={schema}"))
    finally:
        admin.execute(f"DROP SCHEMA {schema} CASCADE")
        admin.close()


def crashed_run(store) -> str:
    with pytest.raises(Crash):
        Engine(handlers([], crash_at=State.SYNTHESIZE), store=store).run("every api call returns 503")
    with store._connect() as conn:
        return conn.execute("SELECT run_id FROM agent_runs").fetchone()[0]


def test_a_crashed_run_continues_from_postgres(store):
    run_id, after = crashed_run(store), []
    run = Engine(handlers(after), store=store).resume(run_id)
    assert after == ["SYNTHESIZE"] and run.state == State.DONE
    again = store.load(run_id)
    assert again.data == run.data and [s.to_state for s in again.trace] == [s.to_state for s in run.trace]


def test_double_click_only_the_first_save_wins(store):
    run_id = crashed_run(store)
    a, b = store.load(run_id), store.load(run_id)          # both see 5 steps
    a.data["answer"], b.data["answer"] = "report A", "report B"
    a.move(State.DONE, "A"); b.move(State.DONE, "B")
    store.save(a)
    with pytest.raises(AlreadySaved):
        store.save(b)
    assert store.load(run_id).data["answer"] == "report A"   # B changed nothing, not even agent_runs


def test_the_engine_shows_the_winners_report(store):
    run_id = crashed_run(store)
    def slow(run):                                           # while we write, the other click finishes
        other = store.load(run_id)
        other.data["answer"] = "report A"
        other.move(State.DONE, "A")
        store.save(other)
        run.data["answer"] = "report B"
        return State.DONE, "B"
    run = Engine({State.SYNTHESIZE: slow}, store=store).resume(run_id)
    assert run.state == State.DONE and run.data["answer"] == "report A"


def test_unknown_run(store):
    with pytest.raises(KeyError):
        store.load("000000000000")


def test_reply_is_saved_in_postgres_too(store):
    from test_reply import check_reply
    check_reply(store)
