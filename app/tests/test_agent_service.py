"""Our real engine and the real local Postgres, with fake steps in place of the model.
Skipped if Postgres is off. Uses its own schema, removed after."""
import uuid

import psycopg
import pytest

from app.services import agent
from app.services.conversations import Conversations
from state_machine.postgres_store import PostgresStore
from state_machine.states import State


def fake_handlers() -> dict:
    """A request without an error code is vague, like in our real CLASSIFY."""
    def classify(run):
        if "KP-" in run.request:
            return State.PLAN, "specific"
        run.data["ask_back"] = "Which system?"
        return State.NEEDS_INPUT, "vague"

    def synthesize(run):
        run.data["answer"] = f"report about: {run.request}"
        return State.DONE, "written"

    return {State.CLASSIFY: classify,
            State.PLAN: lambda run: (State.RETRIEVE, "planned"),
            State.RETRIEVE: lambda run: (State.VERIFY, "found"),
            State.VERIFY: lambda run: (State.SYNTHESIZE, "enough"),
            State.SYNTHESIZE: synthesize}


@pytest.fixture
def db(monkeypatch):
    try:
        admin = psycopg.connect(agent.DSN, connect_timeout=2, autocommit=True)
    except psycopg.OperationalError:
        pytest.skip("Postgres is not running")
    schema = f"test_{uuid.uuid4().hex[:8]}"
    admin.execute(f"CREATE SCHEMA {schema}")
    try:
        dsn = psycopg.conninfo.make_conninfo(agent.DSN, options=f"-csearch_path={schema}")
        store, conversations = PostgresStore(dsn), Conversations(dsn)
        monkeypatch.setattr(agent, "store", lambda: store)
        monkeypatch.setattr(agent, "conversations", lambda: conversations)
        monkeypatch.setattr(agent, "handlers", fake_handlers)
        admin.execute(f"SET search_path TO {schema}")
        yield admin
    finally:
        admin.execute(f"DROP SCHEMA {schema} CASCADE")
        admin.close()


def ask(text: str, chat: str | None = None) -> str:
    return "".join(t for kind, t in agent.work(text, chat) if kind == "answer")


def runs(db) -> list:
    return db.execute("SELECT request, state FROM agent_runs ORDER BY updated_at").fetchall()


def test_steps_come_before_the_answer(db):
    out = list(agent.work("KP-4012 errors"))
    assert out == [("step", "Understanding the request...\n"), ("step", "Searching our documents...\n"),
                   ("step", "Writing the answer...\n"), ("answer", "report about: KP-4012 errors")]


def test_the_second_message_continues_the_waiting_run(db):
    assert ask("payments are failing", "chat-1") == "Which system?"
    assert ask("KP-4012 on callback-receiver", "chat-1").startswith("report about: payments are failing")
    assert runs(db) == [("payments are failing\nKP-4012 on callback-receiver", "DONE")]      # one run, not two


def test_two_chats_do_not_mix(db):
    ask("payments are failing", "chat-1")
    assert ask("KP-9001 in the app", "chat-2") == "report about: KP-9001 in the app"
    assert ("payments are failing", "NEEDS_INPUT") in runs(db)                               # chat-1 still waits


def test_after_a_finished_report_the_next_message_is_a_new_run(db):
    ask("KP-4012 errors", "chat-1")
    assert ask("KP-9001 errors", "chat-1") == "report about: KP-9001 errors"
    assert len(runs(db)) == 2


def test_a_third_reply_starts_a_new_run(db):
    for text in ("payments are failing", "it is just broken", "please hurry"):
        assert ask(text, "chat-1") == "Which system?"
    assert ask("KP-4012 errors", "chat-1") == "report about: KP-4012 errors"                 # not an error page
    assert len(runs(db)) == 2


def test_without_a_conversation_id_nothing_is_remembered(db):
    ask("payments are failing")
    ask("KP-4012 errors")
    assert len(runs(db)) == 2 and db.execute("SELECT count(*) FROM chat_runs").fetchone()[0] == 0


def test_a_crash_ends_the_stream_without_showing_details(monkeypatch):
    def broken():
        raise RuntimeError("password=secret")
    monkeypatch.setattr(agent, "handlers", broken)
    assert ask("KP-4012 errors") == "The run failed: RuntimeError"
