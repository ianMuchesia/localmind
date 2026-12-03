"""Brute-force search: compare the question with EVERY chunk (numpy dot product).

This is the baseline. It is always exact; Chroma/FAISS (blocks 3.4-3.5) must match its answers.
Run from rag-engine/:  python -m rag.search "what does KP-4012 mean?"
"""


from __future__ import annotations

import argparse
import sys
import time
from dataclasses import dataclass

import numpy as np

from .embed_corpus import load_embeddings
from .embeddings import EmbedError, embed


@dataclass(frozen=True)
class Hit:
    rank: int       # 1 = best
    score: float    # cosine similarity, -1..1 (higher = closer in meaning)
    chunk: dict     # the chunk record from chunks-<strategy>.jsonl


def top_k(query: np.ndarray, vectors: np.ndarray, k: int) -> list[tuple[int, float]]:
    """(row index, score) of the k rows closest to `query`, best first.

    All vectors have length 1, so the dot product IS the cosine similarity.
    """
    if k <= 0 or len(vectors) == 0:
        return []
    scores = vectors @ query                       # one score per chunk, in one go
    k = min(k, len(scores))
    best = np.argpartition(-scores, k - 1)[:k]     # the k best, in no order (fast)
    best = best[np.argsort(-scores[best])]         # sort only those k
    return [(int(i), float(scores[i])) for i in best]


class BruteForceSearch:
    """Load the vectors once, then answer many questions."""

    def __init__(self, strategy: str = "recursive") -> None:
        self.strategy = strategy
        self.vectors, self.chunks = load_embeddings(strategy)

    def search(self, question: str, k: int = 5) -> list[Hit]:
        q = embed([question], "query")[0]
        return [Hit(rank, score, self.chunks[i])
                for rank, (i, score) in enumerate(top_k(q, self.vectors, k), start=1)]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="search")
    p.add_argument("question")
    p.add_argument("--strategy", default="recursive", choices=["fixed", "recursive"])
    p.add_argument("-k", type=int, default=5)
    args = p.parse_args(argv)

    engine = BruteForceSearch(args.strategy)
    t0 = time.perf_counter()
    try:
        q = embed([args.question], "query")[0]
    except EmbedError as exc:
        print(f"failed: {exc}", file=sys.stderr)
        return 1
    t1 = time.perf_counter()
    found = top_k(q, engine.vectors, args.k)
    t2 = time.perf_counter()

    print(f"\n{args.question!r}  ({args.strategy}, {len(engine.chunks)} chunks)")
    print(f"embed question: {(t1 - t0) * 1000:.0f} ms   search: {(t2 - t1) * 1000:.2f} ms\n")
    for rank, (i, score) in enumerate(found, start=1):
        c = engine.chunks[i]
        status = "" if c["metadata"]["status"] == "current" else f"  [{c['metadata']['status'].upper()}]"
        first = c["text"].split("\n", 1)[-1].replace("\n", " ")[:110]
        print(f"{rank}. {score:.3f}  {c['chunk_id']:10} {c['section'][:30]!r}{status}\n   {first}")
    return 0


if __name__ == "__main__":
    sys.exit(main())