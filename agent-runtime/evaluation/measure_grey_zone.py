"""Measure internal RAG cosine scores on internal vs external requests, and check the grey-zone margin.

Run from agent-runtime/:
  python -m evaluation.measure_grey_zone              (embeddings only, ~5-10 s)
  python -m evaluation.measure_grey_zone --check-web  (also queries SearXNG on borderline bugs, ~30 s, no LLM)
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "rag-engine") not in sys.path:
    sys.path.insert(0, str(ROOT / "rag-engine"))

from rag.embeddings import embed  # noqa: E402
from rag.generate import RAG  # noqa: E402

HERE = Path(__file__).resolve().parent
INTERNAL_FILE = HERE / "requests_e2e.jsonl"
WEB_EXAM_FILE = HERE / "web_requests.jsonl"
SCORES_FILES = [ROOT / "search-engine" / "evaluation" / "scores.json",
                ROOT / "search-engine" / "evaluation" / "scores_new.json"]
OUT = HERE / "results" / "grey-zone.json"
GREY_TOP = 0.78


def best_internal_scores(rag: RAG, texts: list[str]) -> list[float]:
    vecs = embed(texts, "query")
    scores = rag.current_vectors @ vecs.T   # shape: (n_chunks, n_queries)
    return [round(float(scores[:, i].max()), 3) for i in range(len(texts))]


def check_web_margin(rag: RAG) -> int:
    """No LLM: compare internal cosine vs real SearXNG web cosine on borderline internal + external bugs."""
    from state_machine.cli import web_search
    from state_machine.handlers import WebSearchDown

    e2e = [json.loads(line) for line in INTERNAL_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    internal_inv = [r for r in e2e if r["expect"] == "answer" and r["task"] == "investigation"]
    inv_scores = best_internal_scores(rag, [r["request"] for r in internal_inv])
    borderline_int = [
        {"id": r["id"], "kind": "internal", "internal_score": s, "request": r["request"]}
        for r, s in zip(internal_inv, inv_scores) if s <= GREY_TOP
    ]

    web_exam = [json.loads(line) for line in WEB_EXAM_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    ext_items = [r for r in web_exam if r["expect"] == "web"]
    ext_scores = best_internal_scores(rag, [r["request"] for r in ext_items])
    borderline_ext = [
        {"id": r["id"], "kind": "external", "internal_score": s, "request": r["request"]}
        for r, s in zip(ext_items, ext_scores)
    ]

    rows = []
    print(f"\nChecking {len(borderline_int)} borderline internal + {len(borderline_ext)} external bugs against SearXNG...\n")
    print(f"{'id':4} {'kind':8} {'int':>6} {'web':>6} {'diff':>7}  request")
    for item in borderline_int + borderline_ext:
        try:
            found, _ = web_search(item["request"])
            web_score = round(max((s for _, s, _ in found), default=0.0), 3)
        except WebSearchDown as exc:
            print(f"{item['id']:4} ERROR: {exc}")
            return 1
        diff = round(web_score - item["internal_score"], 3)
        row = {**item, "web_score": web_score, "diff": diff}
        rows.append(row)
        print(f"{row['id']:4} {row['kind']:8} {row['internal_score']:6.3f} {web_score:6.3f} {diff:+7.3f}  {row['request'][:55]}",
              flush=True)
        time.sleep(2)

    print("\n--- Margin scan: web wins if web_score >= internal_score + margin ---")
    print(f"{'margin':>6}  {'internal kept':>14}  {'external -> web':>16}")
    int_rows = [r for r in rows if r["kind"] == "internal"]
    ext_rows = [r for r in rows if r["kind"] == "external"]
    for m in (0.00, 0.02, 0.04, 0.05, 0.06, 0.08):
        int_kept = sum(r["web_score"] < r["internal_score"] + m for r in int_rows)
        ext_web = sum(r["web_score"] >= r["internal_score"] + m for r in ext_rows)
        print(f"{m:+6.2f}  {int_kept:>7}/{len(int_rows):<6}  {ext_web:>9}/{len(ext_rows)}")

    out_path = HERE / "results" / "grey-zone-margin.json"
    out_path.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print(f"\nsaved {out_path.relative_to(HERE.parent)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="measure_grey_zone")
    p.add_argument("--check-web", action="store_true",
                   help="test borderline internal + 5.6 external bugs against live SearXNG (no LLM)")
    args = p.parse_args(argv)

    rag = RAG()
    if args.check_web:
        return check_web_margin(rag)

    e2e = [json.loads(line) for line in INTERNAL_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    internal_inv = [r for r in e2e if r["expect"] == "answer" and r["task"] == "investigation"]
    internal_q = [r for r in e2e if r["expect"] == "answer" and r["task"] == "question"]

    external = []
    for path in SCORES_FILES:
        for row in json.loads(path.read_text(encoding="utf-8")):
            if row["kind"] in ("good", "long report") and row.get("score") is not None:
                external.append({"kind": row["kind"], "question": row["question"], "web_score": row["score"]})

    inv_scores = best_internal_scores(rag, [r["request"] for r in internal_inv])
    q_scores = best_internal_scores(rag, [r["request"] for r in internal_q])
    ext_scores = best_internal_scores(rag, [r["question"] for r in external])

    for r, s in zip(internal_inv, inv_scores):
        r["internal_score"] = s
    for r, s in zip(internal_q, q_scores):
        r["internal_score"] = s
    for r, s in zip(external, ext_scores):
        r["internal_score"] = s
        r["web_wins"] = r["web_score"] > s

    print("\n--- Internal investigations (15 from requests_e2e.jsonl) ---")
    print(f"min={min(inv_scores):.3f}  median={sorted(inv_scores)[len(inv_scores)//2]:.3f}  max={max(inv_scores):.3f}")
    for r in sorted(internal_inv, key=lambda x: x["internal_score"]):
        print(f"  {r['id']:4}  internal={r['internal_score']:.3f}  {r['request'][:70]}")

    print("\n--- External tech questions & long reports (24 from scores*.json) ---")
    print(f"internal min={min(ext_scores):.3f}  median={sorted(ext_scores)[len(ext_scores)//2]:.3f}  max={max(ext_scores):.3f}")
    wins = sum(r["web_wins"] for r in external)
    print(f"web_score > internal_score: {wins}/{len(external)}")
    for r in sorted(external, key=lambda x: x["internal_score"], reverse=True):
        tag = "WEB" if r["web_wins"] else "INT"
        print(f"  {tag:3}  int={r['internal_score']:.3f}  web={r['web_score']:.3f}  ({r['kind']:11}) {r['question'][:55]}")

    print("\n--- Cut-off scan: if grey zone is [0.66, X] ---")
    print(f"{'X':>5}  {'external caught (<=X)':>22}  {'internal needing web (<=X)':>27}")
    for x in (0.72, 0.74, 0.76, 0.78, 0.80, 0.82):
        ext_caught = sum(s <= x for s in ext_scores)
        int_grey = sum(s <= x for s in inv_scores)
        print(f"{x:5.2f}  {ext_caught:>10}/{len(ext_scores):<11}  {int_grey:>12}/{len(inv_scores)}")

    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({
        "internal_investigations": [{"id": r["id"], "internal_score": r["internal_score"], "request": r["request"]} for r in internal_inv],
        "internal_questions": [{"id": r["id"], "internal_score": r["internal_score"], "request": r["request"]} for r in internal_q],
        "external": external,
    }, indent=1), encoding="utf-8")
    print(f"\nsaved {OUT.relative_to(HERE.parent)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
