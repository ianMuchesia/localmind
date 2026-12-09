"""Grade the RAG answers on the gold set - no judge model, only checks against the answer key.

For each question: did it say "I don't know" (gate or LLM)? Which docs did it cite? Is one of them
correct? Did it cite an outdated/contradicting doc? Did it cite an id we never gave it (made up)?
It can NOT see half-wrong text (e.g. "KP-4021 ... Not a duplicate") - read the saved answers for that.

Run from rag-engine/:
  python -m rag.answer_eval --limit 5           (quick check)
  python -m rag.answer_eval --label kaggle-t4   (all 50, saves results/answers-*.json)
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
from datetime import datetime, timezone

from .embeddings import EmbedError
from .evaluate import RESULTS, load_gold
from .generate import LLM, MIN_COSINE, RAG, Answer, LLMError, check_citations


def grade(g: dict, a: Answer) -> dict:
    cited = set(a.cited)
    return {"id": g["id"], "category": g["category"], "question": g["question"], "answer": a.text,
            "sources": a.sources, "cited": a.cited, "relevant": g["relevant"],
            "dont_know": "i don't know" in a.text.lower(),
            "gate": a.refused_by_gate,
            "cites_relevant": bool(cited & set(g["relevant"])),
            "cites_avoid": bool(cited & set(g["avoid"])),
            "fake_citations": a.fake_citations,
            "top_cosine": round(a.top_cosine, 3), "llm_s": round(a.llm_s, 2),
            "tokens_per_s": round(a.tokens_per_s, 1)}


def summarise(rows: list[dict]) -> dict:
    ans = [r for r in rows if r["relevant"]]
    none = [r for r in rows if not r["relevant"]]
    llm = sorted(r["llm_s"] for r in rows if not r["gate"])
    pct = lambda xs, q: xs[min(len(xs) - 1, int(q * len(xs)))] if xs else 0.0
    return {
        "answerable": len(ans),
        "cites_relevant": sum(r["cites_relevant"] for r in ans),
        "answerable_said_dont_know": sum(r["dont_know"] for r in ans),
        "answerable_refused_by_gate": sum(r["gate"] for r in ans),
        "answerable_no_citation": sum(not r["cited"] and not r["dont_know"] for r in ans),
        "no_answer": len(none),
        "no_answer_said_dont_know": sum(r["dont_know"] for r in none),
        "no_answer_refused_by_gate": sum(r["gate"] for r in none),
        "cites_avoid_doc": sum(r["cites_avoid"] for r in rows),
        "made_up_citations": sum(len(r["fake_citations"]) for r in rows),
        "llm_calls": len(llm),
        "llm_s_p50": pct(llm, .5), "llm_s_p95": pct(llm, .95),
        "tokens_per_s_median": statistics.median(r["tokens_per_s"] for r in rows if not r["gate"]) if llm else 0.0,
    }


def gpu_name() -> str:
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=10).stdout.strip()
        return out.splitlines()[0] if out else "cpu"
    except (OSError, subprocess.TimeoutExpired):
        return "cpu"


def report(rows: list[dict], gpu: str) -> dict:
    s = summarise(rows)
    print(f"\nmodel {LLM}  gpu {gpu}  gate cosine {MIN_COSINE}  questions {len(rows)}\n")
    print(f"answerable {s['answerable']}: cites a correct doc {s['cites_relevant']} | "
          f"said I don't know {s['answerable_said_dont_know']} (gate {s['answerable_refused_by_gate']}) | "
          f"answered without any citation {s['answerable_no_citation']}")
    print(f"no-answer  {s['no_answer']}: said I don't know {s['no_answer_said_dont_know']} "
          f"(gate {s['no_answer_refused_by_gate']}, LLM {s['no_answer_said_dont_know'] - s['no_answer_refused_by_gate']})")
    print(f"cited an outdated/contradicting doc: {s['cites_avoid_doc']}   made-up citations: {s['made_up_citations']}")
    print(f"LLM calls {s['llm_calls']}: p50 {s['llm_s_p50']:.1f} s  p95 {s['llm_s_p95']:.1f} s  "
          f"median {s['tokens_per_s_median']:.1f} tokens/s")
    for r in rows:
        if r["fake_citations"]:
            print(f"   made up in {r['id']}: {r['fake_citations']}  (given {r['sources']})")
    return s


def regrade(path: str) -> int:
    """Apply the current grading rules to answers saved earlier (e.g. after fixing a grader bug)."""
    with open(path, encoding="utf-8") as f:
        saved = json.load(f)
    gold = {g["id"]: g for g in load_gold()}
    rows = []
    for r in saved["rows"]:
        cited, fake = check_citations(r["answer"], r["sources"])
        a = Answer(r["answer"], r["sources"], cited, fake, r["gate"], r["top_cosine"], r["llm_s"], r["tokens_per_s"])
        rows.append(grade(gold[r["id"]], a))
    report(rows, saved["config"]["gpu"])
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="answer_eval")
    p.add_argument("--limit", type=int, default=0, help="only the first N questions (0 = all)")
    p.add_argument("--label", default="local", help="machine label for the results file (no hostnames)")
    p.add_argument("--no-save", action="store_true")
    p.add_argument("--regrade", metavar="FILE", help="grade the answers saved in FILE again (no LLM calls)")
    args = p.parse_args(argv)

    if args.regrade:
        return regrade(args.regrade)
    gold = load_gold()[: args.limit or None]
    rag = RAG()
    rows = []
    try:
        for g in gold:
            r = grade(g, rag.ask(g["question"]))
            rows.append(r)
            how = "GATE" if r["gate"] else f"{r['llm_s']:5.1f}s"
            mark = ("ok " if r["cites_relevant"] else "-- ") if g["relevant"] else ("ok " if r["dont_know"] else "-- ")
            print(f"{mark}{r['id']:4} {how:>6}  cited {r['cited']}  {r['answer'][:70]!r}", flush=True)
    except (EmbedError, LLMError) as exc:
        print(f"failed: {exc}", file=sys.stderr)
        return 1

    gpu = gpu_name()
    s = report(rows, gpu)
    if not args.no_save:
        RESULTS.mkdir(exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        name = f"answers-{stamp}-{args.label}-{LLM.replace(':', '_')}.json"
        out = {"config": {"model": LLM, "gpu": gpu, "gate": MIN_COSINE, "label": args.label},
               "summary": s, "rows": rows}
        (RESULTS / name).write_text(json.dumps(out, indent=1), encoding="utf-8")
        print(f"\nsaved results/{name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
