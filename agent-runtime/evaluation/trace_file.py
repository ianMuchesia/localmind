"""Save everything the model saw and said, so a wrong answer can be traced without running it again."""

from __future__ import annotations

import json
from dataclasses import replace


def record(tools, calls: list[dict]):
    """Same tools, but every LLM call is also written to `calls`: full prompts, schema and reply (or the error).
    Use a NEW list per request: a timed-out call that answers late then cannot land in the next request's trace."""
    def wrap(fn):
        def call(system: str, user: str, *schema):
            entry = {"system": system, "user": user, "schema": schema[0] if schema else None, "reply": None}
            calls.append(entry)
            try:
                entry["reply"] = fn(system, user, *schema)
            except Exception as exc:
                entry["error"] = repr(exc)
                raise
            return entry["reply"]
        return call
    return replace(tools, llm=wrap(tools.llm), llm_json=wrap(tools.llm_json) if tools.llm_json else None)


def _block(value: object) -> str:
    text = value if isinstance(value, str) else json.dumps(value, indent=1, ensure_ascii=False)
    return f"````text\n{text}\n````"


def to_markdown(rows: list[dict]) -> str:
    """One section per request, in the order things happened. Nothing is cut."""
    out = ["# Full traces", "", "Search for an id, for example `# b07`."]
    for r in rows:
        out += ["", f"# {r['id']} - grader: {'PASS' if r['passed'] else 'FAIL'}", "", "## Request", _block(r["request"]),
                f"Expected: {r['expect']}, documents {r['docs']}", "", "## Path"]
        out += [f"- {s}" for s in r.get("trace", [])]
        for n, c in enumerate(r.get("calls", []), 1):
            out += ["", f"## LLM call {n}: rules (system)", _block(c["system"]), f"## LLM call {n}: input (user)",
                    _block(c["user"])]
            if c["schema"]:
                out += [f"## LLM call {n}: forced JSON shape", _block(json.dumps(c["schema"]))]
            out += [f"## LLM call {n}: raw reply", _block(c.get("error") or c["reply"])]
        out += ["", "## Final answer", _block(r.get("answer") or r.get("ask_back") or "(none)")]
    return "\n".join(out) + "\n"
