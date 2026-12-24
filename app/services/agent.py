"""Runs our agent and tells the caller each step while it works."""
import queue
import sys
from collections.abc import Iterator
from functools import cache
from pathlib import Path
from threading import Thread

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "agent-runtime"))   # our engine from Phase 4
from state_machine.cli import STEP_TIMEOUT_S, open_store, real_tools  # noqa: E402
from state_machine.engine import Engine  # noqa: E402
from state_machine.handlers import make_handlers  # noqa: E402
from state_machine.states import Run, State, TransitionError  # noqa: E402

from state_machine.store import Store  # noqa: E402

from rag.pg_store import DSN  # noqa: E402

from app.services.conversations import Conversations  # noqa: E402



STEPS = {
    State.CLASSIFY: "Understanding the request...",
    State.RETRIEVE: "Searching our documents...",
    State.SEARCH: "Searching the web...",
    State.SYNTHESIZE: "Writing the answer...",
}

class StepStore:
    """Save with our real store, then tell the user which step comes next."""

    def __init__(self, store: Store, steps: queue.Queue) -> None:
        self.store = store
        self.steps = steps
        self.load = store.load

    def save(self, run: Run) -> None:
        self.store.save(run)                   # our Phase 4 store does the saving
        if run.state in STEPS:
            self.steps.put(STEPS[run.state])   # the only new thing


@cache
def store() -> Store:
    return open_store("postgres")              # localmind-pg, the same tables as the black window

@cache
def handlers() -> dict:
    return make_handlers(real_tools(web=True))   # loads the documents once, not for every request


@cache
def conversations() -> Conversations:
    store()                                    # makes agent_runs first, our table points to it
    return Conversations(DSN)


def start_or_continue(engine: Engine, request: str, conversation_id: str | None) -> Run:
    if conversation_id is None:                # curl, or a chat page that sends no id
        return engine.run(request)
    waiting = conversations().waiting_run(conversation_id)
    try:
        run = engine.reply(waiting, request) if waiting else engine.run(request)
    except TransitionError:                    # it already got 2 replies: start again with this message
        run = engine.run(request)
    conversations().remember(conversation_id, run.run_id)
    return run

def final_text(run: Run) -> str:
    if run.state == State.NEEDS_INPUT:
        return run.data["ask_back"]
    if run.state == State.FAILED:
        return f"The run failed: {run.trace[-1].reason}"
    warning = "" if run.data.get("grounded", True) else "WARNING: this answer cites no valid source - do not trust it.\n\n"
    hint = "\n\n" + run.data["hint"] if "hint" in run.data else ""
    return warning + run.data["answer"] + hint


def work(request: str, conversation_id: str | None = None) -> Iterator[tuple[str, str]]:    
    """Run the engine in a thread. Gives ("step", ...) while it works, then ("answer", ...) line by line."""
    steps: queue.Queue = queue.Queue()
    result = {}

    def run_engine() -> None:
        try:
            engine = Engine(handlers(), timeout_s=STEP_TIMEOUT_S, store=StepStore(store(), steps))
            run = start_or_continue(engine, request, conversation_id)
            result["text"] = final_text(run)
        except Exception as exc:               # never leave the user with an open, silent response
            result["text"] = f"The run failed: {type(exc).__name__}"
        finally:
            steps.put(None)

    Thread(target=run_engine, daemon=True).start()
    while (step := steps.get()) is not None:
        yield "step", step + "\n"
    for line in result["text"].splitlines(keepends=True):     # checked first, streamed after
        yield "answer", line