"""The agent's states and the allowed moves between them. No LLM, no tools - just the rules.

Like a transaction (PENDING -> SUCCESS / FAILED): one state at a time, only listed moves allowed,
and every move is written to a trace so we can explain the run afterwards.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum

class State(str, Enum):
    RECEIVED = "RECEIVED"       # request arrived and saved
    CLASSIFY = "CLASSIFY"       # what kind of task is it?
    PLAN = "PLAN"               # which steps and tools are allowed?
    RETRIEVE = "RETRIEVE"       # search our internal docs (Phase 3 RAG)
    SEARCH = "SEARCH"           # search the web (Phase 5, SearXNG)
    VERIFY = "VERIFY"           # enough evidence? if not, go back
    SYNTHESIZE = "SYNTHESIZE"   # write the answer / report
    NEEDS_INPUT = "NEEDS_INPUT" # stopped: request too vague, waiting for the user to add details
    DONE = "DONE"               # finished
    FAILED = "FAILED"           # stopped with an error



# The only moves allowed. FAILED is not listed: any working state may fail.
ALLOWED: dict[State, set[State]] = {
    State.RECEIVED: {State.CLASSIFY},
    State.CLASSIFY: {State.PLAN, State.NEEDS_INPUT},                    # vague request = ask back, don't guess
    State.PLAN: {State.RETRIEVE, State.SEARCH},
    State.RETRIEVE: {State.SEARCH, State.VERIFY},
    State.SEARCH: {State.VERIFY},
    State.VERIFY: {State.RETRIEVE, State.SEARCH, State.SYNTHESIZE},   # going back = "not enough evidence"
    State.SYNTHESIZE: {State.DONE, State.SEARCH},                      # SEARCH = our documents did not answer it
    State.NEEDS_INPUT: {State.CLASSIFY},                               # only when the user replies (Engine.reply)
    State.DONE: set(),
    State.FAILED: set(),
}



MAX_VISITS = 3   # no state may run more than 3 times in one run (stops endless VERIFY -> RETRIEVE loops)


class TransitionError(RuntimeError):
    """A move the rules don't allow: wrong order, run already finished, or too many loops."""


@dataclass(frozen=True)
class Step:
    """One line of the trace."""
    from_state: State
    to_state: State
    reason: str
    at: str   # UTC time, ISO format
    
    
    
@dataclass
class Run:
    request: str
    run_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    state: State = State.RECEIVED
    trace: list[Step] = field(default_factory=list)
    data: dict = field(default_factory=dict)   # what the steps produce: task type, plan, evidence, answer
    
    
    
    @property
    def finished(self) -> bool:
        return self.state in (State.DONE, State.FAILED)

    @property
    def waiting(self) -> bool:
        """The agent asked the user something. Nothing runs until Engine.reply()."""
        return self.state == State.NEEDS_INPUT

    def visits(self, state: State) -> int:
        """How many times the run has entered this state."""
        return sum(1 for step in self.trace if step.to_state == state)
    
    
    def move(self, to: State, reason: str) -> None:
        """Go to the next state if the rules allow it, and write it in the trace. Refused = nothing changes."""
        if self.finished:
            raise TransitionError(f"run {self.run_id} already {self.state.value}")
        if to != State.FAILED:
            if to not in ALLOWED[self.state]:
                raise TransitionError(f"{self.state.value} -> {to.value} is not allowed")
            if self.visits(to) >= MAX_VISITS:
                raise TransitionError(f"{to.value} already ran {MAX_VISITS} times")
        now = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
        self.trace.append(Step(self.state, to, reason, now))
        self.state = to
