"""ChromaDB store: the SAME vectors as search.py, inside a real local vector database.

Run from rag-engine/:
  python -m rag.chroma_store build --strategy recursive
  python -m rag.chroma_store search "what is the API rate limit per minute?" --current-only
  python -m rag.chroma_store compare --strategy recursive
"""


from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING

import chromadb
import numpy as np
from chromadb.config import Settings

from .embed_corpus import DATA, load_embeddings
from .embeddings import EmbedError, embed
from .search import top_k


if TYPE_CHECKING:
    from chromadb.api import ClientAPI
    from chromadb.api.models.Collection import Collection

CHROMA_DIR = DATA / "chroma"
QUESTIONS = [
    "why are payment callbacks rejected as invalid?",
    "what does error KP-4021 mean?",
    "what is the API rate limit per minute?",
    "how do I restart the callback worker?",
    "how long before an idle session is logged out?",
]


def open_client(path: Path = CHROMA_DIR) -> ClientAPI:
    """A Chroma database kept in a folder. Telemetry OFF: nothing leaves the machine."""
    return chromadb.PersistentClient(path=str(path), settings=Settings(anonymized_telemetry=False))



def build_collection(client: ClientAPI, name: str, vectors: np.ndarray, chunks: list[dict]) -> Collection:
    """Delete + recreate the collection, then load OUR vectors (Chroma embeds nothing itself)."""
    if name in {c.name for c in client.list_collections()}:
        client.delete_collection(name)
    col = client.create_collection(name, embedding_function=None,
                                   configuration={"hnsw": {"space": "cosine"}})
    for s in range(0, len(chunks), 100):              # add in batches of 100
        part = chunks[s:s + 100]
        col.add(ids=[c["chunk_id"] for c in part],
                embeddings=vectors[s:s + 100].tolist(),
                documents=[c["text"] for c in part],
                metadatas=[{**c["metadata"], "section": c["section"]} for c in part])
    return col




def _print_raw(res: dict) -> None:
    """Show exactly what Chroma sent back. Every field is a list PER QUESTION; we ask one -> [0]."""
    print("--- raw Chroma result ---")
    print(f"keys: {list(res.keys())}")
    for key in ("ids", "distances", "metadatas", "documents", "embeddings"):
        val = res.get(key)
        if val is None:
            print(f"{key}: None  (not asked for in include=...)")
            continue
        first = val[0]
        if key == "documents":
            first = [d[:50].replace("\n", " ") + "..." for d in first]
        print(f"{key}: {len(val)} question(s); question 0 ->")
        for item in first:
            print(f"    {item}")
    print("-------------------------\n")


def query(col: Collection, qvec: np.ndarray, k: int = 5, current_only: bool = False,
          show_raw: bool = False) -> list[dict]:
    """Best first. Chroma returns DISTANCE (1 - cosine), so we turn it back into a score."""
    res = col.query(query_embeddings=[qvec.tolist()], n_results=k,
                    where={"status": "current"} if current_only else None,
                    include=["documents", "metadatas", "distances"])
    if show_raw:
        _print_raw(res)
    return [{"chunk_id": i, "score": 1.0 - d, "metadata": m, "text": t}
            for i, d, m, t in zip(res["ids"][0], res["distances"][0],
                                  res["metadatas"][0], res["documents"][0])]


def _folder_kib(path: Path) -> float:
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file()) / 1024


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="chroma_store")
    p.add_argument("command", choices=["build", "search", "compare"])
    p.add_argument("question", nargs="?", default="")
    p.add_argument("--strategy", default="recursive", choices=["fixed", "recursive"])
    p.add_argument("-k", type=int, default=5)
    p.add_argument("--current-only", action="store_true", help="skip superseded documents")
    p.add_argument("--raw", action="store_true", help="print Chroma's raw response")
    args = p.parse_args(argv)
    name = f"kiboko-{args.strategy}"
    client = open_client()

    if args.command == "build":
        vectors, chunks = load_embeddings(args.strategy)
        t0 = time.perf_counter()
        col = build_collection(client, name, vectors, chunks)
        print(f"built {name}: {col.count()} chunks in {time.perf_counter() - t0:.2f} s; "
              f"folder {CHROMA_DIR} = {_folder_kib(CHROMA_DIR):.0f} KiB")
        for f in sorted(CHROMA_DIR.rglob("*")):
            if f.is_file():
                print(f"   {f.relative_to(CHROMA_DIR)}  {f.stat().st_size / 1024:.0f} KiB")
        return 0

    col = client.get_collection(name, embedding_function=None)
    try:
        if args.command == "search":
            if not args.question:
                p.error("search needs a question")
            q = embed([args.question], "query")[0]
            t0 = time.perf_counter()
            hits = query(col, q, args.k, args.current_only, show_raw=args.raw)
            print(f"\n{args.question!r}  ({name}, current_only={args.current_only})  "
                  f"chroma query: {(time.perf_counter() - t0) * 1000:.2f} ms\n")
            for r, h in enumerate(hits, start=1):
                tag = "" if h["metadata"]["status"] == "current" else "  [SUPERSEDED]"
                first = h["text"].split("\n", 1)[-1].replace("\n", " ")[:110]
                print(f"{r}. {h['score']:.3f}  {h['chunk_id']:10} {h['metadata']['section'][:30]!r}{tag}\n   {first}")
            return 0

        # compare: does Chroma return the same top-k as our exact brute-force search?
        vectors, chunks = load_embeddings(args.strategy)
        qvecs = embed(QUESTIONS, "query")
        same = 0
        for question, q in zip(QUESTIONS, qvecs):
            brute = [chunks[i]["chunk_id"] for i, _ in top_k(q, vectors, args.k)]
            chroma = [h["chunk_id"] for h in query(col, q, args.k)]
            same += brute == chroma
            mark = "SAME" if brute == chroma else "DIFF"
            print(f"{mark}  {question}\n      brute:  {brute}\n      chroma: {chroma}")
        print(f"\n{same}/{len(QUESTIONS)} questions: identical top-{args.k} (same chunks, same order)")
        return 0
    except EmbedError as exc:
        print(f"failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
