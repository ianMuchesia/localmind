"""The engine with FAKE handlers (no LLM): normal run, retries, crashes, timeouts, refused moves, loops."""

import time

from state_machine.engine import Engine
from state_machine.states import MAX_VISITS, State


def fake_handlers() -> dict:
    """Each fake step writes something into run.data and says where to go next."""
    def classify(run):
        run.data["task"] = "investigation"
        return State.PLAN, "looks like an investigation"

    def plan(run):
        run.data["plan"] = ["retrieve"]
        return State.RETRIEVE, "internal docs first"

    def retrieve(run):
        run.data["evidence"] = ["RUN-006"]
        return State.VERIFY, "found 1 doc"

    def verify(run):
        return State.SYNTHESIZE, "evidence is enough"

    def synthesize(run):
        run.data["answer"] = "Check the shared secret [RUN-006]."
        return State.DONE, "report written"

    return {State.CLASSIFY: classify, State.PLAN: plan, State.RETRIEVE: retrieve,
            State.VERIFY: verify, State.SYNTHESIZE: synthesize}


def states(run):
    return [s.to_state for s in run.trace]


def test_normal_run_reaches_done_with_all_results():
    run = Engine(fake_handlers()).run("Why are callbacks failing?")
    assert run.state == State.DONE
    assert states(run) == [State.CLASSIFY, State.PLAN, State.RETRIEVE, State.VERIFY, State.SYNTHESIZE, State.DONE]
    assert run.data["answer"] == "Check the shared secret [RUN-006]."


def test_a_crash_is_retried_once_then_the_run_continues():
    h = fake_handlers()
    calls = {"n": 0}

    def flaky_retrieve(run):
        calls["n"] += 1
        if calls["n"] == 1:
            raise ConnectionError("vector DB not reachable")
        return State.VERIFY, "found on second try"

    h[State.RETRIEVE] = flaky_retrieve
    run = Engine(h, retries=1).run("q")
    assert run.state == State.DONE and calls["n"] == 2


def test_a_step_that_keeps_crashing_fails_the_run_with_the_reason():
    h = fake_handlers()

    def broken(run):
        raise ConnectionError("vector DB not reachable")

    h[State.RETRIEVE] = broken
    run = Engine(h, retries=1).run("q")
    assert run.state == State.FAILED
    assert run.trace[-1].reason == "RETRIEVE raised ConnectionError: vector DB not reachable"


def test_a_slow_step_times_out():
    h = fake_handlers()

    def slow(run):
        time.sleep(1.0)
        return State.VERIFY, "too late"

    h[State.RETRIEVE] = slow
    started = time.perf_counter()
    run = Engine(h, timeout_s=0.1, retries=0).run("q")
    assert run.state == State.FAILED and "timed out" in run.trace[-1].reason
    assert time.perf_counter() - started < 0.8          # the engine did not wait for the slow step


def test_a_handler_cannot_skip_steps():
    h = fake_handlers()
    h[State.CLASSIFY] = lambda run: (State.SYNTHESIZE, "skip straight to the answer")
    run = Engine(h).run("q")
    assert run.state == State.FAILED
    assert "CLASSIFY -> SYNTHESIZE is not allowed" in run.trace[-1].reason


def test_endless_verify_loop_is_stopped():
    h = fake_handlers()
    h[State.VERIFY] = lambda run: (State.RETRIEVE, "not enough evidence")
    run = Engine(h).run("q")
    assert run.state == State.FAILED
    assert f"RETRIEVE already ran {MAX_VISITS} times" in run.trace[-1].reason


def test_missing_handler_fails_cleanly():
    h = fake_handlers()
    del h[State.VERIFY]
    run = Engine(h).run("q")
    assert run.state == State.FAILED and run.trace[-1].reason == "no handler for VERIFY"
