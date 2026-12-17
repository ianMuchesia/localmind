"""Save a run after every move, so it can continue after a crash.

A store has two functions: save(run) and load(run_id). The engine knows only these two,
so the file store can be replaced by a Postgres store without changing the engine.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import asdict
from pathlib import Path
from typing import Protocol

from .states import Run, State, Step


class AlreadySaved(RuntimeError):
    """Someone else saved this step of this run first (for example a double click)."""


class Store(Protocol):
    def save(self, run: Run) -> None: ...
    def load(self, run_id: str) -> Run: ...   # KeyError = no such run


def to_dict(run: Run) -> dict:
    return {"run_id": run.run_id, "request": run.request, "state": run.state.value,
            "trace": [asdict(s) for s in run.trace], "data": run.data}


def from_dict(d: dict) -> Run:
    trace = [Step(State(s["from_state"]), State(s["to_state"]), s["reason"], s["at"]) for s in d["trace"]]
    return Run(d["request"], d["run_id"], State(d["state"]), trace, d["data"])


class FileStore:
    """One JSON file per run. For learning and one machine only; production = a database."""

    def __init__(self, folder: Path) -> None:
        self.folder = Path(folder)

    def path(self, run_id: str) -> Path:
        if not re.fullmatch(r"[0-9a-f]{12}", run_id):          # an id, never a path like ../../secret
            raise ValueError(f"not a run id: {run_id!r}")
        return self.folder / f"{run_id}.json"

    def save(self, run: Run) -> None:
        """Write a new file, then swap it in. A crash while writing leaves the old file whole."""
        path = self.path(run.run_id)
        self.folder.mkdir(parents=True, exist_ok=True)
        new = path.with_suffix(".tmp")
        new.write_text(json.dumps(to_dict(run), indent=1, ensure_ascii=False), encoding="utf-8")
        os.replace(new, path)

    def load(self, run_id: str) -> Run:
        path = self.path(run_id)
        if not path.exists():
            raise KeyError(f"no run {run_id}")
        return from_dict(json.loads(path.read_text(encoding="utf-8")))
