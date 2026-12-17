"""Human in the loop: a vague run waits, the user replies, and the SAME run continues."""

import pytest

from state_machine.engine import Engine
from state_machine.states import State, TransitionError
from state_machine.store import FileStore
from test_store import handlers


def engine(store, seen):
    """CLASSIFY is vague until the request holds an error code. Every request it sees goes to `seen`."""
    def classify(run):
        seen.append(run.request)
        if "KP-" in run.request:
            return State.PLAN, "specific"
        run.data["ask_back"] = "Which system?"
        return State.NEEDS_INPUT, "vague"
    return Engine({**handlers([]), State.CLASSIFY: classify}, store=store)


def check_reply(store):
    seen = []
    run = engine(store, seen).run("payments are failing")
    assert run.state == State.NEEDS_INPUT and store.load(run.run_id).data["ask_back"] == "Which system?"
    done = engine(store, seen).reply(run.run_id, "KP-4012 on callback-receiver")      # a new engine = days later
    assert done.run_id == run.run_id and done.state == State.DONE
    assert seen[-1] == "payments are failing\nKP-4012 on callback-receiver"
    assert "ask_back" not in done.data
    saved = store.load(run.run_id)
    assert saved.request == seen[-1] and len(saved.trace) == 8                        # one history, both parts


def test_reply_continues_the_same_run(tmp_path):
    check_reply(FileStore(tmp_path))


def test_vague_replies_are_limited_to_two(tmp_path):
    store, seen = FileStore(tmp_path), []
    run = engine(store, seen).run("payments are failing")
    for text in ("it is just broken", "please hurry"):
        assert engine(store, seen).reply(run.run_id, text).state == State.NEEDS_INPUT
    with pytest.raises(TransitionError):
        engine(store, seen).reply(run.run_id, "KP-4012")
    assert "KP-4012" not in store.load(run.run_id).request                            # refused = nothing changed


def test_resume_without_a_reply_keeps_waiting(tmp_path):
    store, seen = FileStore(tmp_path), []
    run = engine(store, seen).run("payments are failing")
    assert engine(store, seen).resume(run.run_id).state == State.NEEDS_INPUT
    assert len(seen) == 1                                                             # nothing ran


def test_reply_is_refused_when_not_waiting_or_empty(tmp_path):
    store, seen = FileStore(tmp_path), []
    done = engine(store, seen).run("KP-4012 errors")
    with pytest.raises(ValueError, match="not waiting"):
        engine(store, seen).reply(done.run_id, "more")
    waiting = engine(store, seen).run("payments are failing")
    with pytest.raises(ValueError, match="empty"):
        engine(store, seen).reply(waiting.run_id, "  ")
