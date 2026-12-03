"""Retrieval evaluation against the gold set (answer key: question -> correct DOCUMENTS).

Run from rag-engine/:
  python -m rag.evaluate --strategy recursive
  python -m rag.evaluate --strategy recursive --current-only
  python -m rag.evaluate --strategy recursive --backend pg      (needs: python -m rag.pg_store build)
  python -m rag.evaluate --strategy recursive --rerank minilm   (search 20, reranker keeps the best 5)
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .embed_corpus import load_embeddings
from .embeddings import EmbedError, embed
from .rerank import CrossEncoderReranker, rerank
from .search import top_k

ROOT = Path(__file__).resolve().parent.parent
GOLD = ROOT.parent / "synthetic-enterprise-data" / "evaluation-dataset" / "gold.jsonl"
RESULTS = ROOT / "results"
CATEGORIES = ["direct", "lookalike", "code", "similar-incident", "outdated", "contradiction", "secret"]

Retriever = Callable[[np.ndarray, int], list[tuple[str, float, str]]]   # (vector, k) -> [(doc_id, score, text)]


def load_gold(path: Path = GOLD) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def score(retrieved: list[str], relevant: list[str], avoid: list[str]) -> dict:
    """Metrics for ONE question. `retrieved` = the doc id of each returned chunk, best first."""
    rel = set(relevant)
    first = next((rank for rank, d in enumerate(retrieved, start=1) if d in rel), None)
    return {
        "hit": first is not None,                                  # a correct doc anywhere in top k
        "rr": 1.0 / first if first else 0.0,                       # 1st -> 1, 2nd -> 0.5, 3rd -> 0.33
        "precision": sum(d in rel for d in retrieved) / len(retrieved) if retrieved else 0.0,
        "avoid_hit": any(d in set(avoid) for d in retrieved),      # outdated/contradicting doc showed up
    }


def brute_retriever(strategy: str, current_only: bool) -> Retriever:
    vectors, chunks = load_embeddings(strategy)
    if current_only:                                               # filter BEFORE searching
        keep = [i for i, c in enumerate(chunks) if c["metadata"]["status"] == "current"]
        vectors, chunks = vectors[keep], [chunks[i] for i in keep]

    def run(q: np.ndarray, k: int) -> list[tuple[str, float, str]]:
        return [(chunks[i]["doc_id"], s, chunks[i]["text"]) for i, s in top_k(q, vectors, k)]
    return run


def pg_retriever(strategy: str, current_only: bool) -> Retriever:
    import psycopg
    from .pg_store import DSN, search
    conn = psycopg.connect(DSN, connect_timeout=5)

    def run(q: np.ndarray, k: int) -> list[tuple[str, float, str]]:
        return [(h["chunk_id"].split("#")[0], h["score"], h["content"])
                for h in search(conn, strategy, q, k, current_only)]
    return run


def summarise(rows: list[dict]) -> dict:
    if not rows:
        return {"n": 0, "hit": 0.0, "mrr": 0.0, "precision": 0.0}
    return {"n": len(rows),
            "hit": statistics.mean(r["hit"] for r in rows),
            "mrr": statistics.mean(r["rr"] for r in rows),
            "precision": statistics.mean(r["precision"] for r in rows)}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="evaluate")
    p.add_argument("--strategy", default="recursive", choices=["fixed", "recursive"])
    p.add_argument("--backend", default="brute", choices=["brute", "pg"])
    p.add_argument("-k", type=int, default=5)
    p.add_argument("--current-only", action="store_true", help="skip superseded documents")
    p.add_argument("--rerank", default="none", choices=["none", "minilm", "mmarco"],
                   help="re-order the search results with a local cross-encoder")
    p.add_argument("--candidates", type=int, default=20, help="how many search results the reranker reads")
    p.add_argument("--no-save", action="store_true")
    args = p.parse_args(argv)

    gold = load_gold()
    make = brute_retriever if args.backend == "brute" else pg_retriever
    run = make(args.strategy, args.current_only)
    reranker = CrossEncoderReranker(args.rerank) if args.rerank != "none" else None
    try:
        embed(["warm up"], "query")                                # first call loads the model: don't time it
        rows = []
        for g in gold:
            t0 = time.perf_counter()
            q = embed([g["question"]], "query")[0]
            t1 = time.perf_counter()
            found = run(q, args.candidates if reranker else args.k)
            t2 = time.perf_counter()
            if reranker:                                           # re-read the candidates, keep the best k
                found = rerank(reranker, g["question"], found, args.k)
            t3 = time.perf_counter()
            docs = [d for d, *_ in found]
            rows.append({**g, "retrieved": docs, "top_score": round(found[0][1], 3) if found else 0.0,
                         "embed_ms": (t1 - t0) * 1000, "search_ms": (t2 - t1) * 1000,
                         "rerank_ms": (t3 - t2) * 1000,
                         **score(docs, g["relevant"], g["avoid"])})
    except EmbedError as exc:
        print(f"failed: {exc}", file=sys.stderr)
        return 1

    k = args.k
    answerable = [r for r in rows if r["relevant"]]
    print(f"\nbackend={args.backend} strategy={args.strategy} k={k} current_only={args.current_only} "
          f"rerank={args.rerank}{f' (of {args.candidates})' if reranker else ''} "
          f"questions={len(rows)}\n")
    print(f"{'category':18} {'n':>3} {'hit@'+str(k):>7} {'MRR':>6} {'P@'+str(k):>6}")
    for cat in CATEGORIES + ["ALL answerable"]:
        group = answerable if cat == "ALL answerable" else [r for r in answerable if r["category"] == cat]
        s = summarise(group)
        if s["n"]:
            print(f"{cat:18} {s['n']:>3} {s['hit']:>7.2f} {s['mrr']:>6.2f} {s['precision']:>6.2f}")

    trap = [r for r in rows if r["avoid"]]
    print(f"\noutdated/contradicting doc in top {k}: {sum(r['avoid_hit'] for r in trap)}/{len(trap)} questions")
    for r in trap:
        print(f"   {r['id']} {'AVOID DOC FOUND' if r['avoid_hit'] else 'clean':16} {r['question']}")

    missing = [r for r in rows if r["category"] == "missing"]
    median_ok = statistics.median(r["top_score"] for r in answerable)
    print(f"\nno-answer questions: top score {[r['top_score'] for r in missing]} "
          f"vs answerable median {median_ok:.3f}  (a big gap = we could refuse below a threshold)")

    emb = sorted(r["embed_ms"] for r in rows)
    srch = sorted(r["search_ms"] for r in rows)
    rr_ms = sorted(r["rerank_ms"] for r in rows)
    pct = lambda xs, q: xs[min(len(xs) - 1, int(q * len(xs)))]
    print(f"\nlatency ms  embed p50 {pct(emb, .5):.0f} p95 {pct(emb, .95):.0f}   "
          f"search p50 {pct(srch, .5):.2f} p95 {pct(srch, .95):.2f}   "
          f"rerank p50 {pct(rr_ms, .5):.0f} p95 {pct(rr_ms, .95):.0f}")

    misses = [r for r in answerable if not r["hit"]]
    print(f"\nmisses ({len(misses)}):")
    for r in misses:
        print(f"   {r['id']} [{r['category']}] {r['question']}\n      wanted {r['relevant']}  got {r['retrieved']}")

    if not args.no_save:
        RESULTS.mkdir(exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        name = f"eval-{stamp}-{args.backend}-{args.strategy}{'-current' if args.current_only else ''}{'-rr-' + args.rerank if reranker else ''}.json"
        out = {"config": vars(args), "summary": summarise(answerable), "rows": rows}
        (RESULTS / name).write_text(json.dumps(out, indent=1), encoding="utf-8")
        print(f"\nsaved results/{name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())