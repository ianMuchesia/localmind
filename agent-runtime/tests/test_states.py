"""The rules of the state machine: allowed moves, terminal states, loop limit, trace. No LLM."""

import pytest

from state_machine.states import ALLOWED, MAX_VISITS, Run, State, TransitionError

HAPPY_PATH = [State.CLASSIFY, State.PLAN, State.RETRIEVE, State.VERIFY, State.SYNTHESIZE, State.DONE]


def test_happy_path_reaches_done_and_traces_every_move():
    run = Run("Why are callbacks failing?")
    for s in HAPPY_PATH:
        run.move(s, f"go to {s.value}")
    assert run.state == State.DONE and run.finished
    assert [(t.from_state, t.to_state) for t in run.trace][:2] == [(State.RECEIVED, State.CLASSIFY),
                                                                   (State.CLASSIFY, State.PLAN)]
    assert len(run.trace) == len(HAPPY_PATH)
    assert run.trace[0].reason == "go to CLASSIFY" and run.trace[0].at.endswith("+00:00")


def test_skipping_a_step_is_refused_and_changes_nothing():
    run = Run("q")
    with pytest.raises(TransitionError, match="RECEIVED -> RETRIEVE is not allowed"):
        run.move(State.RETRIEVE, "skip classify and plan")
    assert run.state == State.RECEIVED and run.trace == []


def test_failed_is_allowed_from_any_state_and_ends_the_run():
    run = Run("q")
    run.move(State.CLASSIFY, "start")
    run.move(State.PLAN, "classified")
    run.move(State.FAILED, "planner crashed")
    assert run.finished
    with pytest.raises(TransitionError, match="already FAILED"):
        run.move(State.RETRIEVE, "try again")


def test_done_is_final():
    run = Run("q")
    for s in HAPPY_PATH:
        run.move(s, "ok")
    with pytest.raises(TransitionError, match="already DONE"):
        run.move(State.FAILED, "too late")


def test_verify_can_send_the_run_back_but_not_forever():
    run = Run("q")
    run.move(State.CLASSIFY, "start")
    run.move(State.PLAN, "classified")
    run.move(State.RETRIEVE, "plan says docs first")
    run.move(State.VERIFY, "check evidence")
    loops = 0
    with pytest.raises(TransitionError, match=f"RETRIEVE already ran {MAX_VISITS} times"):
        while True:                                   # not enough evidence, again and again
            run.move(State.RETRIEVE, "not enough evidence")
            run.move(State.VERIFY, "check again")
            loops += 1
    assert run.visits(State.RETRIEVE) == MAX_VISITS and loops == MAX_VISITS - 1
    assert run.state == State.VERIFY                  # the refused move changed nothing


def test_every_state_has_rules_and_every_working_state_can_reach_done():
    assert set(ALLOWED) == set(State)
    for start in State:
        if start in (State.DONE, State.FAILED, State.NEEDS_INPUT):
            assert ALLOWED[start] == set()            # terminal: no way out
            continue
        seen, todo = set(), [start]
        while todo:                                    # walk the arrows
            s = todo.pop()
            if s not in seen:
                seen.add(s)
                todo.extend(ALLOWED[s])
        assert State.DONE in seen, f"{start} can never finish"


def test_each_run_gets_its_own_id():
    assert Run("a").run_id != Run("b").run_id
