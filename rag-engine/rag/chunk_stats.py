"""Chunk the corpus with both strategies, print statistics and one example, save JSONL.

Run from rag-engine/:
    python -m rag.chunk_stats
    python -m rag.chunk_stats --show INC-004
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from dataclasses import asdict
from pathlib import Path

from .chunking import STRATEGIES, Chunk, chunk_corpus
from .ingestion import IngestError, load_corpus

HERE = Path(__file__).resolve().parent
CORPUS = HERE.parents[1] / "synthetic-enterprise-data"
OUT = HERE.parent / "data"


def stats(chunks: list[Chunk]) -> dict[str, float]:
    sizes = [c.n_words for c in chunks]
    per_doc: dict[str, int] = {}
    for c in chunks:
        per_doc[c.doc_id] = per_doc.get(c.doc_id, 0) + 1
    return {"chunks": len(chunks), "words_min": min(sizes), "words_median": statistics.median(sizes),
            "words_max": max(sizes), "docs_with_1_chunk": sum(1 for n in per_doc.values() if n == 1),
            "max_chunks_in_one_doc": max(per_doc.values())}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="chunk_stats")
    p.add_argument("--corpus", type=Path, default=CORPUS)
    p.add_argument("--show", default="INC-004", help="print the chunks of this document id")
    args = p.parse_args(argv)
    try:
        docs = load_corpus(args.corpus)
    except IngestError as exc:
        print(f"ingestion failed: {exc}", file=sys.stderr)
        return 2
    print(f"loaded {len(docs)} documents "
          f"({sum(1 for d in docs if d.status == 'superseded')} superseded) from {args.corpus.name}\n")
    OUT.mkdir(exist_ok=True)
    for name in STRATEGIES:
        chunks = chunk_corpus(docs, name)
        s = stats(chunks)
        print(f"{name:10} " + "  ".join(f"{k}={v}" for k, v in s.items()))
        with (OUT / f"chunks-{name}.jsonl").open("w", encoding="utf-8") as f:
            for c in chunks:
                f.write(json.dumps(asdict(c), ensure_ascii=False) + "\n")
    for name in STRATEGIES:
        doc_chunks = [c for c in chunk_corpus(docs, name) if c.doc_id == args.show]
        print(f"\n===== {args.show} with '{name}': {len(doc_chunks)} chunks =====")
        for c in doc_chunks:
            preview = c.text if len(c.text) < 400 else c.text[:400] + " ..."
            print(f"\n--- {c.chunk_id}  ({c.n_words} words)  section={c.section!r}\n{preview}")
    print(f"\nsaved: {OUT / 'chunks-fixed.jsonl'} and chunks-recursive.jsonl")
    return 0


if __name__ == "__main__":
    sys.exit(main())
