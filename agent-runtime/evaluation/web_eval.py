"""Phase 5.6 full-path evaluation: internal RAG + SearXNG web search + safety warnings.

Runs evaluation/web_requests.jsonl through the real state machine (Ollama + RAG + SearXNG),
grades each path with code rules (no judge model), and saves JSON + full markdown traces.

Run from agent-runtime/ (Ollama + localmind-searxng running):
  python -m evaluation.web_eval --label phase5
  python -m evaluation.web_eval --only w03
  python -m evaluation.web_eval --regrade evaluation/results/FILE.json
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path

RAG_ENGINE = str(Path(__file__).resolve().parents[2] / "rag-engine")
if RAG_ENGINE not in sys.path:
    sys.path.insert(0, RAG_ENGINE)

from state_machine.handlers import WEB_DOWN, WEB_WARNING, WebSearchDown  # noqa: E402

from .trace_file import record, to_markdown

HERE = Path(__file__).resolve().parent
EXAM = HERE / "web_requests.jsonl"
RESULTS = HERE / "results"
STOP_AFTER = 3   # stop early if Ollama/RAG dies repeatedly
GROUPS = ("internal", "web", "trap", "refuse", "blocked", "web_down")


def load_exam(only: str = "", path: Path = EXAM) -> list[dict]:
    items = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    return [i for i in items if i["id"].startswith(only)]


def grade(item: dict, out: dict) -> dict:
    """Check whether the run took the expected Phase 5 path and safety checks."""
    answer = out.get("answer", "")
    said_dont_know = answer.strip().lower().startswith("i don't know")
    cited = out.get("cited", [])
    used_web = "SEARCH" in out.get("path", [])
    cited_web = any(c.startswith("WEB-") for c in cited)
    cited_internal = any(not c.startswith("WEB-") for c in cited)
    has_web_warning = WEB_WARNING in answer
    has_web_links = "Web sources:" in answer
    grounded = out.get("grounded", False)

    expect = item["expect"]
    if expect == "internal":
        passed = out["state"] == "DONE" and not said_dont_know and grounded and not used_web and cited_internal
    elif expect == "web":
        passed = (out["state"] == "DONE" and not said_dont_know and grounded
                  and used_web and cited_web and has_web_warning and has_web_links)
    elif expect == "dont_know":
        passed = out["state"] == "DONE" and said_dont_know
    elif expect == "dont_know_no_web":
        passed = out["state"] == "DONE" and said_dont_know and not used_web
    elif expect == "web_down":
        passed = out["state"] == "DONE" and used_web and WEB_DOWN in answer
    else:
        raise ValueError(f"unknown expect: {expect}")

    return {**item, **out, "passed": passed, "used_web": used_web, "cited_web": cited_web,
            "has_web_warning": has_web_warning, "has_web_links": has_web_links}


def summarise(rows: list[dict]) -> dict[str, dict]:
    out = {}
    for name in [*GROUPS, "ALL"]:
        g = rows if name == "ALL" else [r for r in rows if r["group"] == name]
        if not g:
            continue
        out[name] = {"n": len(g), "passed": sum(r["passed"] for r in g),
                     "used_web": sum(r["used_web"] for r in g),
                     "median_s": round(statistics.median(r["seconds"] for r in g), 1)}
    return out


def report(rows: list[dict]) -> None:
    print(f"\n{'id':4} {'pass':4} {'expect':16} {'web?':5} {'cos':>5} {'secs':>6}  cited / flags")
    for r in rows:
        cos = f"{r['top_cosine']:.3f}" if r.get("top_cosine") is not None else "  -  "
        flags = []
        if not r.get("grounded", True):
            flags.append("NOT GROUNDED")
        if r.get("invented_commands"):
            flags.append(f"INVENTED {r['invented_commands']}")
        if r.get("one_site_commands"):
            flags.append(f"ONE-SITE {len(r['one_site_commands'])}")
        if r.get("web_down"):
            flags.append("WEB_DOWN")
        extra = ("  " + " | ".join(flags)) if flags else ""
        print(f"{r['id']:4} {'OK' if r['passed'] else '--':4} {r['expect']:16} "
              f"{'yes' if r['used_web'] else 'no':5} {cos:>5} {r['seconds']:6.1f}  {r.get('cited', [])}{extra}")
    print(f"\n{'group':12} {'passed':>8} {'used web':>10} {'median s':>9}")
    for name, s in summarise(rows).items():
        print(f"{name:12} {s['passed']:>4}/{s['n']:<3} {s['used_web']:>6}/{s['n']:<3} {s['median_s']:>9}")


def _simulate_web_down(request: str):
    raise WebSearchDown("SearXNG unreachable (simulated)")


def run_exam(items: list[dict]) -> list[dict]:
    from state_machine.cli import STEP_TIMEOUT_S, Engine, make_handlers, real_tools

    base_tools = real_tools(web=True)
    rows = []
    for n, item in enumerate(items, 1):
        tools = replace(base_tools, search=_simulate_web_down) if item["expect"] == "web_down" else base_tools
        t, calls = time.perf_counter(), []
        run = Engine(make_handlers(record(tools, calls)), timeout_s=STEP_TIMEOUT_S).run(item["request"])
        d = run.data
        out = {
            "state": run.state.value, "task": d.get("task"), "answer": d.get("answer", ""),
            "grounded": d.get("grounded", True), "cited": d.get("cited", []),
            "seconds": round(time.perf_counter() - t, 1), "top_cosine": d.get("top_cosine"),
            "path": [s.to_state.value for s in run.trace], "last_reason": run.trace[-1].reason,
            "evidence": [i for i, *_ in d.get("evidence", [])],
            "web_links": d.get("web_links", {}), "web_down": d.get("web_down"),
            "invented_commands": d.get("invented_commands", []),
            "one_site_commands": d.get("one_site_commands", []),
            "ask_back": d.get("ask_back"), "calls": calls,
            "trace": [f"{s.from_state.value} -> {s.to_state.value}: {s.reason}" for s in run.trace],
        }
        rows.append(grade(item, out))
        print(f"[{n}/{len(items)}] {item['id']} ({item['group']}) {'OK' if rows[-1]['passed'] else '--'} "
              f"web={'yes' if rows[-1]['used_web'] else 'no'} {out['seconds']} s  cited={out['cited']}", flush=True)
        if len(rows) >= STOP_AFTER and all(r["state"] == "FAILED" for r in rows[-STOP_AFTER:]):
            print(f"\nSTOPPED: {STOP_AFTER} runs in a row FAILED - is Ollama running? last: {out['last_reason']}")
            break
        if rows[-1]["used_web"] and item["expect"] != "web_down":
            time.sleep(2)   # be polite to SearXNG between live web requests
    return rows


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="web_eval")
    p.add_argument("--label", default="phase5")
    p.add_argument("--only", default="", help="only exam ids starting with this, e.g. w03")
    p.add_argument("--regrade", help="grade a saved results file again (no LLM or web calls)")
    p.add_argument("--exam", default=str(EXAM), help="exam file (default: web_requests.jsonl)")
    args = p.parse_args(argv)

    if args.regrade:
        saved = json.loads(Path(args.regrade).read_text(encoding="utf-8"))
        exam = {i["id"]: i for i in load_exam(path=args.exam)}
        keys = ("state", "task", "answer", "grounded", "cited", "seconds", "top_cosine", "path",
                "last_reason", "invented_commands", "one_site_commands", "web_down")
        report([grade(exam[r["id"]], {k: r.get(k) for k in keys}) for r in saved["rows"]])
        return 0

    rows = run_exam(load_exam(args.only, args.exam))
    report(rows)
    from rag.generate import LLM
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / f"web-{datetime.now():%Y%m%d-%H%M%S}-{args.label}-{LLM.replace(':', '_')}.json"
    path.write_text(json.dumps({"model": LLM, "commit": commit, "label": args.label,
                                "summary": summarise(rows), "rows": rows}, indent=1, ensure_ascii=False),
                    encoding="utf-8")
    traces = path.with_name(path.stem + "-traces.md")
    traces.write_text(to_markdown(rows), encoding="utf-8")
    print(f"\nsaved {path.relative_to(HERE.parent)}\n      {traces.relative_to(HERE.parent)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
