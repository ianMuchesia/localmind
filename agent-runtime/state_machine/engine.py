"""The engine: walks the states, calling one handler per state, with a time limit, retries and failure handling.

A handler does the work of ONE state (classify, retrieve, ...) and SUGGESTS the next state.
The engine checks that suggestion against the rules (Run.move) - the handler/LLM never decides alone.
"""



from __future__ import annotations


import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as StepTimeout

from .states import Run, State, TransitionError
from .store import AlreadySaved, Store

log = logging.getLogger(__name__)



Handler = Callable[[Run], tuple[State, str]]   # does one state's work -> (next state, why)
TIMEOUT_S = 120.0   # per step (a CPU LLM answer can take ~50 s)
RETRIES = 1         # a step that crashes or times out is tried once more, then the run fails

class Engine:
    def __init__(self, handlers: dict[State, Handler], timeout_s: float = TIMEOUT_S,
                 retries: int = RETRIES, store: Store | None = None) -> None:
        self.handlers = handlers
        self.timeout_s = timeout_s
        self.retries = retries
        self.store = store                                    # None = keep the run in memory only

    def _move(self, run: Run, to: State, reason: str) -> None:
        """Move, then save. The saved state is the step that must work NEXT."""
        run.move(to, reason)
        if self.store is not None:
            self.store.save(run)

    def _call(self, handler: Handler, run: Run) -> tuple[State, str]:
        """Run one handler with a time limit. Python can't kill a thread: on timeout it is abandoned."""
        pool = ThreadPoolExecutor(max_workers=1)
        try:
            return pool.submit(handler, run).result(timeout=self.timeout_s)
        finally:
            pool.shutdown(wait=False)

    def run(self, request: str) -> Run:
        run = Run(request)
        log.info("run %s received", run.run_id)
        self._move(run, State.CLASSIFY, "request received")
        return self._loop(run)

    def resume(self, run_id: str) -> Run:
        """Continue a saved run. The step that was cut off runs again from its start, so steps must be safe to repeat."""
        if self.store is None:
            raise ValueError("no store: nothing was saved")
        run = self.store.load(run_id)
        log.info("run %s continues at %s", run.run_id, run.state.value)
        return self._loop(run)                                # already finished -> the loop does nothing

    def reply(self, run_id: str, text: str) -> Run:
        """The user answers the agent's question: add it to the request and classify again.
        MAX_VISITS lets CLASSIFY run 3 times, so a run accepts at most 2 replies (then TransitionError)."""
        if self.store is None:
            raise ValueError("no store: nothing was saved")
        run = self.store.load(run_id)
        if not run.waiting:
            raise ValueError(f"run {run_id} is at {run.state.value}, it is not waiting for a reply")
        if not text.strip():
            raise ValueError("the reply is empty")
        run.request += "\n" + text.strip()
        run.data = {}                                         # the old notes ("vague", the question) are out of date
        try:
            self._move(run, State.CLASSIFY, f"user replied: {text.strip()}")
        except AlreadySaved:                                  # the reply was sent twice
            return self.store.load(run_id)
        return self._loop(run)

    def _loop(self, run: Run) -> Run:
        try:
            return self._work(run)
        except AlreadySaved as exc:                           # the other one won: show ITS result, not ours
            log.warning("%s; loading the saved run", exc)
            return self.store.load(run.run_id)

    def _work(self, run: Run) -> Run:
        while not (run.finished or run.waiting):
            state = run.state
            handler = self.handlers.get(state)
            if handler is None:
                self._move(run, State.FAILED, f"no handler for {state.value}")
                break
            error = ""
            for attempt in range(1 + self.retries):
                try:
                    to, reason = self._call(handler, run)
                    error = ""
                    break
                except StepTimeout:
                    error = f"{state.value} timed out after {self.timeout_s:g} s"
                except Exception as exc:                      # a bug in the step, or a tool that is down
                    error = f"{state.value} raised {type(exc).__name__}: {exc}"
                log.warning("run %s attempt %d failed: %s", run.run_id, attempt + 1, error)
            if error:
                self._move(run, State.FAILED, error)
                break
            try:
                self._move(run, to, reason)                   # the RULES decide, not the handler
            except TransitionError as exc:
                self._move(run, State.FAILED, f"refused: {exc}")
        log.info("run %s finished: %s", run.run_id, run.state.value)
        return run


