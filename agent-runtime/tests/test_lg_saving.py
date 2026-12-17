"""LangGraph's checkpointer against our local Postgres: crash and continue, and two continues at the same time."""

import uuid

import pytest

pytest.importorskip("langgraph.checkpoint.postgres")   # only in rag-engine/.venv-lc
import psycopg

from lg_agent.graph import build_graph, first_state
from lg_agent.saving import postgres_saver, thread
from rag.pg_store import DSN
from state_machine.states import State
from test_lg_agent import steps


class Crash(BaseException):
    """Like the power going off: no retry rule catches it."""


@pytest.fixture
def saver():
    schema = f"test_{uuid.uuid4().hex[:8]}"
    try:
        admin = psycopg.connect(DSN, connect_timeout=2, autocommit=True)
    except psycopg.OperationalError:
        pytest.skip("Postgres is not running")
    try:
        with postgres_saver(DSN, schema) as s:
            yield s
    finally:
        admin.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
        admin.close()


def path(calls, synthesize):
    def go(name, to):
        def work(run):
            calls.append(name)
            run.data[name] = f"result of {name}"
            return to, "ok"
        return work
    return steps(CLASSIFY=go("CLASSIFY", State.PLAN), PLAN=go("PLAN", State.RETRIEVE),
                 RETRIEVE=go("RETRIEVE", State.VERIFY), VERIFY=go("VERIFY", State.SYNTHESIZE), SYNTHESIZE=synthesize)


def crash(run):
    raise Crash


def writes(report):
    def work(run):
        run.data["answer"] = report
        return State.DONE, report
    return work


def test_a_crashed_run_continues_at_the_cut_off_step(saver):
    config, calls = thread("r1"), []
    with pytest.raises(Crash):
        build_graph(path([], crash), checkpointer=saver).invoke(first_state("x"), config, durability="sync")
    app = build_graph(path(calls, writes("report")), checkpointer=saver)      # a new graph, as after a restart
    assert app.get_state(config).next == ("SYNTHESIZE",)
    out = app.invoke(None, config, durability="sync")
    assert calls == [] and out["data"]["answer"] == "report"                  # no finished step ran again
    assert out["data"]["RETRIEVE"] == "result of RETRIEVE"


def test_two_continues_at_once_the_last_one_wins_silently(saver):
    """Different from our PostgresStore, where the first one wins. This test documents what LangGraph does."""
    config = thread("r2")
    with pytest.raises(Crash):
        build_graph(path([], crash), checkpointer=saver).invoke(first_state("x"), config, durability="sync")

    def slow(run):                                                            # while B writes, A finishes
        build_graph(path([], writes("report A")), checkpointer=saver).invoke(None, config, durability="sync")
        return writes("report B")(run)
    app = build_graph(path([], slow), checkpointer=saver)
    app.invoke(None, config, durability="sync")                               # no error
    assert app.get_state(config).values["data"]["answer"] == "report B"
