"""Embed every chunk of one strategy and save the vectors next to the chunks.

Run from rag-engine/:  python -m rag.embed_corpus --strategy recursive
Reads  data/chunks-<strategy>.jsonl   (made by rag.chunk_stats)
Writes data/emb-<strategy>.npy        (one row of numbers per chunk, same order)
       data/emb-<strategy>.json       (model, dims, timing, chunk ids)
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .embeddings import MODEL, EmbedError, embed

DATA = Path(__file__).resolve().parent.parent / "data"


def load_chunks(strategy: str) -> list[dict]:
    path = DATA / f"chunks-{strategy}.jsonl"
    if not path.exists():
        raise FileNotFoundError(f"{path} not found - run: python -m rag.chunk_stats")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def load_embeddings(strategy: str) -> tuple[np.ndarray, list[dict]]:
    """Vectors and their chunks, row i of the matrix = chunk i."""
    vectors = np.load(DATA / f"emb-{strategy}.npy")
    chunks = load_chunks(strategy)
    meta = json.loads((DATA / f"emb-{strategy}.json").read_text(encoding="utf-8"))
    if meta["chunk_ids"] != [c["chunk_id"] for c in chunks]:
        raise ValueError("chunks changed since embedding - run rag.embed_corpus again")
    return vectors, chunks


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="embed_corpus")
    p.add_argument("--strategy", default="recursive", choices=["fixed", "recursive"])
    p.add_argument("--batch", type=int, default=32)
    args = p.parse_args(argv)

    chunks = load_chunks(args.strategy)
    texts = [c["text"] for c in chunks]
    print(f"embedding {len(texts)} chunks ({args.strategy}) with {MODEL} ...")
    start = time.perf_counter()
    try:
        vectors = embed(texts, "document", batch=args.batch)
    except EmbedError as exc:
        print(f"failed: {exc}\nIs Ollama running? Try: ollama list", file=sys.stderr)
        return 1
    seconds = time.perf_counter() - start

    np.save(DATA / f"emb-{args.strategy}.npy", vectors)
    meta = {"model": MODEL, "strategy": args.strategy, "n": len(chunks), "dims": int(vectors.shape[1]),
            "seconds": round(seconds, 2), "chunks_per_s": round(len(chunks) / seconds, 1),
            "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "chunk_ids": [c["chunk_id"] for c in chunks]}
    (DATA / f"emb-{args.strategy}.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")

    print(f"done: {meta['n']} vectors x {meta['dims']} numbers in {meta['seconds']} s "
          f"({meta['chunks_per_s']} chunks/s)")
    print(f"size on disk: {vectors.nbytes / 1024:.0f} KiB  ->  {DATA / f'emb-{args.strategy}.npy'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())