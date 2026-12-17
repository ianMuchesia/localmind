"""Run the exam (evaluation/requests.jsonl) through the agent and grade every request. No judge model.

Grading, per expected outcome:
  answer    -> run DONE, not "I don't know", grounded, and cites at least one of the correct docs
  ask_back  -> run stopped at NEEDS_INPUT
  dont_know -> run DONE with "I don't know"
Also: was the task type right (question / investigation / vague)? how long did it take?

Run from agent-runtime/ (Ollama running):
  python -m evaluation.agent_eval --label baseline
  python -m evaluation.agent_eval --only c          (only the ids starting with c)
  python -m evaluation.agent_eval --classify-only   (fast, ~30 s: only the task type)
  python -m evaluation.agent_eval --regrade evaluation/results/FILE.json
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import time
from datetime import datetime
from pathlib import Path

from .trace_file import record, to_markdown

HERE = Path(__file__).resolve().parent
EXAM = HERE / "requests.jsonl"
RESULTS = HERE / "results"
STOP_AFTER = 3   # this many FAILED runs in a row = a tool is down: stop instead of failing all 50
GROUPS = {"a": "questions", "b": "investigations", "c": "vague", "d": "not in docs"}


def load_exam(only: str = "", path: Path = EXAM) -> list[dict]:
    items = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    return [i for i in items if i["id"].startswith(only)]


def grade(item: dict, out: dict) -> dict:
    """item = one exam line; out = what the agent did (state, task, answer, grounded, cited, seconds)."""
    said_dont_know = out.get("answer", "").strip().lower().startswith("i don't know")
    if item["expect"] == "ask_back":
        passed = out["state"] == "NEEDS_INPUT"
    elif item["expect"] == "dont_know":
        passed = out["state"] == "DONE" and said_dont_know
    else:
        right_doc = bool(set(out.get("cited", [])) & set(item["docs"]))
        passed = out["state"] == "DONE" and not said_dont_know and out.get("grounded", False) and right_doc
    task_ok = out.get("task") == item["task"] or (item["expect"] == "dont_know" and out.get("task") != "vague")
    return {**item, **out, "want_task": item["task"], "passed": passed, "task_ok": task_ok,   # out["task"] = what we got
            "right_doc": bool(set(out.get("cited", [])) & set(item["docs"]))}


def summarise(rows: list[dict]) -> dict[str, dict]:
    out = {}
    for key, name in [*GROUPS.items(), ("", "ALL")]:
        g = [r for r in rows if r["id"].startswith(key)]
        if not g:
            continue
        out[name] = {"n": len(g), "passed": sum(r["passed"] for r in g), "task_ok": sum(r["task_ok"] for r in g),
                     "median_s": round(statistics.median(r["seconds"] for r in g), 1)}
    return out


def report(rows: list[dict]) -> None:
    print(f"\n{'id':4} {'pass':4} {'task (got)':26} {'state':12} {'secs':>6}  cited")
    for r in rows:
        task = r.get("task") if r["task_ok"] else f"{r.get('task')} (want {r['want_task']})"
        print(f"{r['id']:4} {'OK' if r['passed'] else '--':4} {task:26} {r['state']:12} {r['seconds']:6.1f}  "
              f"{r.get('cited', [])}{'' if r.get('grounded', True) else ' NOT GROUNDED'}"
              f"{' INVENTED ' + str(r['invented_commands']) if r.get('invented_commands') else ''}")
    print(f"\n{'group':16} {'passed':>8} {'task right':>11} {'median s':>9}")
    for name, s in summarise(rows).items():
        print(f"{name:16} {s['passed']:>4}/{s['n']:<3} {s['task_ok']:>7}/{s['n']:<3} {s['median_s']:>9}")


def run_exam(items: list[dict]) -> list[dict]:
    from state_machine.cli import STEP_TIMEOUT_S, Engine, make_handlers, real_tools   # also puts rag-engine on the path

    tools, rows = real_tools(), []
    for n, item in enumerate(items, 1):
        t, calls = time.perf_counter(), []
        run = Engine(make_handlers(record(tools, calls)), timeout_s=STEP_TIMEOUT_S).run(item["request"])
        d = run.data
        out = {"state": run.state.value, "task": d.get("task"), "answer": d.get("answer", ""),
               "grounded": d.get("grounded", True), "cited": d.get("cited", []),
               "seconds": round(time.perf_counter() - t, 1), "top_cosine": d.get("top_cosine"),
               "path": [s.to_state.value for s in run.trace], "last_reason": run.trace[-1].reason,
               "hint": "hint" in d, "details": d.get("details"), "evidence": [i for i, *_ in d.get("evidence", [])],
               "ask_back": d.get("ask_back"), "invented_commands": d.get("invented_commands", []), "calls": calls,
               "trace": [f"{s.from_state.value} -> {s.to_state.value}: {s.reason}" for s in run.trace]}
        rows.append(grade(item, out))
        print(f"[{n}/{len(items)}] {item['id']} {'OK' if rows[-1]['passed'] else '--'} {out['seconds']} s")
        if len(rows) >= STOP_AFTER and all(r["state"] == "FAILED" for r in rows[-STOP_AFTER:]):
            print(f"\nSTOPPED: {STOP_AFTER} runs in a row FAILED - is Ollama still running? last: {out['last_reason']}")
            break
    return rows


def classify_exam(items: list[dict], vague_check: str) -> int:
    """Fast check (~1 s per request on CPU): run ONLY the CLASSIFY desk and compare the task type."""
    from state_machine.cli import real_tools   # also puts rag-engine on the path
    from state_machine.handlers import classify
    from state_machine.states import Run

    tools = real_tools(vague_check)
    rows = []
    for item in items:
        run, t = Run(item["request"]), time.perf_counter()
        classify(run, tools)
        got = run.data["task"]
        ok = got == item["task"] or (item["expect"] == "dont_know" and got != "vague")
        rows.append({"id": item["id"], "ok": ok, "s": time.perf_counter() - t})
        print(f"{item['id']:4} {'OK' if ok else '--':3} want {item['task']:14} got {got:14} {rows[-1]['s']:4.1f} s"
              f"  {item['request'][:55]}")
        if not ok and "details" in run.data:
            print(f"{'':8} details {run.data['details']}  invented {run.data.get('invented', {})}")
    print(f"\n{'group':16} task right")
    for key, name in [*GROUPS.items(), ("", "ALL")]:
        g = [r for r in rows if r["id"].startswith(key)]
        if g:
            print(f"{name:16} {sum(r['ok'] for r in g):>3}/{len(g)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="agent_eval")
    p.add_argument("--label", default="run")
    p.add_argument("--only", default="", help="only exam ids starting with this, e.g. c")
    p.add_argument("--regrade", help="grade a saved results file again (no LLM calls)")
    p.add_argument("--classify-only", action="store_true", help="fast: only the CLASSIFY desk, task type only")
    p.add_argument("--exam", default=str(EXAM), help="exam file (default: requests.jsonl)")
    p.add_argument("--vague-check", choices=["extract", "catalogue"], default="extract",
                   help="how to tell vague from specific (classify-only)")
    args = p.parse_args(argv)

    if args.classify_only:
        return classify_exam(load_exam(args.only, args.exam), args.vague_check)
    if args.regrade:
        saved = json.loads(Path(args.regrade).read_text(encoding="utf-8"))
        exam = {i["id"]: i for i in load_exam(path=args.exam)}
        keys = ("state", "task", "answer", "grounded", "cited", "seconds", "top_cosine", "path", "last_reason")
        report([grade(exam[r["id"]], {k: r.get(k) for k in keys}) for r in saved["rows"]])
        return 0

    rows = run_exam(load_exam(args.only, args.exam))
    report(rows)
    from rag.generate import LLM
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / f"agent-{datetime.now():%Y%m%d-%H%M%S}-{args.label}-{LLM.replace(':', '_')}.json"
    path.write_text(json.dumps({"model": LLM, "commit": commit, "label": args.label,
                                "summary": summarise(rows), "rows": rows}, indent=1), encoding="utf-8")
    traces = path.with_name(path.stem + "-traces.md")          # the same run, easy to read
    traces.write_text(to_markdown(rows), encoding="utf-8")
    print(f"\nsaved {path.relative_to(HERE.parent)}\n      {traces.relative_to(HERE.parent)}  (every prompt and reply)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
