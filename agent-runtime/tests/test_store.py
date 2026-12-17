"""Saving runs: what is saved comes back the same, and a crashed run continues where it stopped."""

import pytest

from state_machine.engine import Engine
from state_machine.states import Run, State
from state_machine.store import FileStore

NEXT = {State.CLASSIFY: State.PLAN, State.PLAN: State.RETRIEVE, State.RETRIEVE: State.VERIFY,
        State.VERIFY: State.SYNTHESIZE, State.SYNTHESIZE: State.DONE}


class Crash(BaseException):
    """Like the power going off: the engine's 'except Exception' does not catch it."""


def handlers(calls, crash_at=None):
    def make(state, to):
        def work(run):
            calls.append(state.value)
            if state == crash_at:
                raise Crash
            run.data[state.value] = f"result of {state.value}"
            return to, "ok"
        return work
    return {s: make(s, to) for s, to in NEXT.items()}


def test_a_crashed_run_continues_and_does_not_repeat_finished_steps(tmp_path):
    store, before, after = FileStore(tmp_path), [], []
    with pytest.raises(Crash):
        Engine(handlers(before, crash_at=State.SYNTHESIZE), store=store).run("every api call returns 503")
    run_id = next(tmp_path.glob("*.json")).stem
    assert store.load(run_id).state == State.SYNTHESIZE               # saved: the step that must work next

    run = Engine(handlers(after), store=FileStore(tmp_path)).resume(run_id)   # a new engine, as after a restart
    assert after == ["SYNTHESIZE"]                                    # only the cut-off step ran again
    assert run.state == State.DONE and run.request == "every api call returns 503"
    assert run.data["RETRIEVE"] == "result of RETRIEVE"               # the notebook survived
    assert [s.to_state.value for s in run.trace] == ["CLASSIFY", "PLAN", "RETRIEVE", "VERIFY", "SYNTHESIZE", "DONE"]


def test_resuming_a_finished_run_does_nothing(tmp_path):
    store, calls = FileStore(tmp_path), []
    run = Engine(handlers(calls), store=store).run("x")
    calls.clear()
    assert Engine(handlers(calls), store=store).resume(run.run_id).state == State.DONE
    assert calls == []


def test_a_crash_while_writing_keeps_the_old_file(tmp_path, monkeypatch):
    store, run = FileStore(tmp_path), Run("x")
    run.move(State.CLASSIFY, "first")
    store.save(run)
    monkeypatch.setattr("state_machine.store.os.replace", lambda a, b: (_ for _ in ()).throw(OSError("power off")))
    run.move(State.PLAN, "second")
    with pytest.raises(OSError):
        store.save(run)
    assert store.load(run.run_id).state == State.CLASSIFY             # old, but whole


def test_a_run_id_cannot_be_a_path(tmp_path):
    with pytest.raises(ValueError):
        FileStore(tmp_path).load("../../secret")
