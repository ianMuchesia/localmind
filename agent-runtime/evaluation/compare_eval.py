"""Same 60 new requests, same documents, same model - three engines: ours, langgraph, hermes.

One grader with the same rules for all three (no judge model):
  answer    -> it answered, says the facts in 'must', nothing from 'must_not', cites a right document and no unknown one
  ask_back  -> it asked for details
  dont_know -> it said "I don't know"
Every request is saved at once, so a run that stops can be started again and continues.

Run from agent-runtime/ (Ollama running):
  python -m evaluation.compare_eval ours
  python -m evaluation.compare_eval hermes --only a0         (only the ids starting with a0)
  python -m evaluation.compare_eval hermes --ids a01,b01 --label again
  python -m evaluation.compare_eval --report                  (the table, from the saved files; no LLM)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

from .agent_eval import GROUPS, load_exam
from .trace_file import record, to_markdown

HERE = Path(__file__).resolve().parent
EXAM = HERE / "requests_compare.jsonl"
RESULTS = HERE / "results" / "compare"
DOCS = HERE.parents[1] / "synthetic-enterprise-data"
STOP_AFTER = 3          # this many broken runs in a row = something is down: stop


# ---------------------------------------------------------------- the grader
def plain(text: str) -> str:
    """Only for comparing: small letters, straight quotes, no ` or *, single spaces."""
    text = text.lower().replace("’", "'").replace("‘", "'")
    return " ".join(re.sub(r"[`*]", "", text).split())


def grade(item: dict, out: dict, documents: dict[str, str]) -> dict:
    """documents = {id: text} of every current document. The same checks for every engine."""
    from rag.generate import check_citations
    from state_machine.handlers import not_in_sources

    answer = plain(out["answer"])
    if out["failed"]:
        did = "failed"
    elif out["asked"]:
        did = "ask_back"
    else:
        did = "dont_know" if answer.startswith("i don't know") else "answer"
    cited, unknown = check_citations(out["answer"], list(documents))
    facts = [any(plain(alt) in answer for alt in group) for group in item["must"]]
    wrong = [bad for bad in item["must_not"] if plain(bad) in answer]
    result = {"did": did, "cited": cited, "unknown_ids": unknown, "facts": facts, "wrong": wrong,
              "right_doc": bool(set(cited) & set(item["docs"])), "facts_ok": all(facts) and not wrong,
              "invented_commands": not_in_sources(out["answer"], "\n".join(documents.values()))}
    passed = did == item["expect"]
    if item["expect"] == "answer":
        passed = passed and result["facts_ok"] and result["right_doc"] and not unknown
    return {**item, **out, **result, "passed": passed}


def current_documents() -> dict[str, str]:
    docs = {}
    for path in sorted(DOCS.rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        if re.search(r"^status: current\s*$", text, re.M):
            docs[re.search(r"^id: (\S+)", text, re.M)[1]] = text
    return docs


# ---------------------------------------------------------------- the engines: request -> what happened
def ours():
    from state_machine.cli import STEP_TIMEOUT_S, Engine, make_handlers, real_tools

    tools = real_tools()

    def ask(request: str) -> dict:
        calls: list[dict] = []
        run = Engine(make_handlers(record(tools, calls)), timeout_s=STEP_TIMEOUT_S).run(request)
        return {"answer": run.data.get("answer") or run.data.get("ask_back") or "",
                "asked": run.state.value == "NEEDS_INPUT", "failed": run.state.value == "FAILED", "calls": calls,
                "trace": [f"{s.from_state.value} -> {s.to_state.value}: {s.reason}" for s in run.trace]}
    return ask


def langgraph():
    from langgraph.checkpoint.memory import InMemorySaver

    from lg_agent.graph import build, first_state
    from state_machine.cli import real_tools

    tools = real_tools()

    def ask(request: str) -> dict:
        calls: list[dict] = []
        app, config = build(record(tools, calls), InMemorySaver()), {"configurable": {"thread_id": "1"}}
        error = ""
        try:
            app.invoke(first_state(request), config)
        except Exception as exc:                      # our engine turns an error into FAILED; LangGraph raises it
            error = repr(exc)
        end = app.get_state(config)
        data, trace = end.values.get("data", {}), list(end.values.get("trace", []))
        refused = bool(trace) and "-> FAILED" in trace[-1]
        return {"answer": data.get("answer") or data.get("ask_back") or "",
                "asked": end.next == ("NEEDS_INPUT",) and not error, "failed": bool(error) or refused,
                "calls": calls, "trace": trace + ([f"ERROR: {error}"] if error else [])}
    return ask


def hermes():
    from hermes import run as h
    from rag.generate import LLM

    work = Path(os.environ.get("HERMES_WORK", Path(tempfile.gettempdir()) / "hermes-work")).resolve()
    docs, home = work / "docs", work / "home"
    before = h.copy_docs(DOCS, docs)
    h.write_config(home, h.model_name(LLM), docs)

    def ask(request: str) -> dict:
        got = h.ask(request, docs, home)
        answer, changed = got["answer"], h.read_folder(docs) != before
        if changed:                                   # it must only read: note it, and give the next one clean files
            h.copy_docs(DOCS, docs)
        call = {"system": "(Hermes adds its own system prompt; it is not in this file)", "user": got["prompt"],
                "schema": None, "reply": answer or got["stderr"] or "(no answer)"}
        return {"answer": answer, "asked": plain(answer).startswith(plain(h.NEED_DETAILS)),
                "failed": not answer or got["timed_out"], "calls": [call], "trace": got["steps"],
                "tool_calls": got["tool_calls"], "tokens": got["tokens"], "exit_code": got["exit_code"],
                "outside": got["outside"], "changed_docs": changed, "error": got["error"] or got["stderr"]}
    return ask


ENGINES = {"ours": ours, "langgraph": langgraph, "hermes": hermes}


# ---------------------------------------------------------------- run and report
def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def run(items: list[dict], ask, path: Path, documents: dict[str, str], about: dict) -> list[dict]:
    rows = load(path) if path.exists() else []
    done = {r["id"] for r in rows}
    if done:
        print(f"{len(done)} already saved in {path.name}, they are skipped")
    path.parent.mkdir(parents=True, exist_ok=True)
    todo = [i for i in items if i["id"] not in done]
    broken: list[dict] = []
    for n, item in enumerate(todo, 1):
        t = time.perf_counter()
        out = ask(item["request"])
        row = {**grade(item, out, documents), "seconds": round(time.perf_counter() - t, 1), **about}
        broken = [*broken, row] if row["did"] == "failed" else []
        if len(broken) >= STOP_AFTER:                 # not the engine's fault: don't save them as its failures
            print(f"STOPPED: {STOP_AFTER} broken runs in a row. Last: {row.get('error') or row['trace'][-1:]}")
            rows = [r for r in rows if r not in broken]
            path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
            break
        rows.append(row)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"[{n}/{len(todo)}] {item['id']} {'OK' if row['passed'] else '--'} {row['did']:9} {row['seconds']:6.1f} s  "
              f"{len(row['trace'])} steps", flush=True)
    path.with_suffix(".md").write_text(to_markdown(rows), encoding="utf-8")
    return rows


def numbers(rows: list[dict]) -> dict:
    answers = [r for r in rows if r["expect"] == "answer"]
    out = {name: f"{sum(r['passed'] for r in g)}/{len(g)}" for key, name in [*GROUPS.items(), ("", "ALL")]
           if (g := [r for r in rows if r["id"].startswith(key)])}
    out |= {"facts right (a+b)": f"{sum(r['facts_ok'] for r in answers)}/{len(answers)}",
            "right document (a+b)": f"{sum(r['right_doc'] for r in answers)}/{len(answers)}",
            "with an invented command": sum(bool(r["invented_commands"]) for r in rows),
            "with an unknown document id": sum(bool(r["unknown_ids"]) for r in rows),
            "failed or stopped": sum(r["did"] == "failed" for r in rows),
            "seconds: middle / longest": f"{statistics.median(r['seconds'] for r in rows):.1f} / "
                                         f"{max(r['seconds'] for r in rows):.1f}"}
    if "outside" in rows[0]:
        out |= {"opened files outside": sum(bool(r["outside"]) for r in rows),
                "changed the documents": sum(r["changed_docs"] for r in rows)}
    return out


def report(folder: Path) -> None:
    saved = {f: rows for f in sorted(folder.glob("*.jsonl")) if (rows := load(f))}
    if not saved:
        print(f"nothing saved in {folder}")
        return
    table = {f.stem: numbers(rows) for f, rows in saved.items()}
    names = list(dict.fromkeys(k for t in table.values() for k in t))
    for title, t in table.items():
        print(f"\n== {title}")
        for name in names:
            if name in t:
                print(f"  {name:30} {t[name]}")
    for f, rows in saved.items():                     # asked twice: same steps? same answer?
        first = saved.get(f.with_name(f.name.replace("-again", "")), [])
        if "-again" in f.stem and first:
            one = {r["id"]: r for r in first}
            pairs = [(one[r["id"]], r) for r in rows if r["id"] in one]
            print(f"\n{f.stem}: same steps {sum(a['trace'] == b['trace'] for a, b in pairs)}/{len(pairs)}, "
                  f"same answer {sum(a['answer'] == b['answer'] for a, b in pairs)}/{len(pairs)}")


def main(argv: list[str] | None = None) -> int:
    import state_machine.cli  # noqa: F401  (puts rag-engine on the path)
    from rag.generate import LLM

    p = argparse.ArgumentParser(prog="compare_eval")
    p.add_argument("engine", nargs="?", choices=list(ENGINES))
    p.add_argument("--report", action="store_true")
    p.add_argument("--only", default="", help="only ids starting with this")
    p.add_argument("--ids", default="", help="only these ids, with commas")
    p.add_argument("--label", default="", help="added to the file name, e.g. again")
    args = p.parse_args(argv)
    if args.report:
        report(RESULTS)
        return 0
    if not args.engine:
        p.error("give an engine, or --report")
    items = load_exam(args.only, EXAM)
    if args.ids:
        items = [i for i in items if i["id"] in args.ids.split(",")]
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    name = "-".join(x for x in (args.engine, re.sub(r"[^\w.]+", "_", LLM), args.label) if x)
    path = RESULTS / f"{name}.jsonl"
    run(items, ENGINES[args.engine](), path, current_documents(), {"engine": args.engine, "model": LLM, "commit": commit})
    print(f"saved {path.name} and the readable {path.stem}.md in {RESULTS.name}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
