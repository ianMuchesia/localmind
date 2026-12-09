"""3.10 - the same retrieval in LangChain: Document + OllamaEmbeddings + InMemoryVectorStore.

Reuses OUR chunks and OUR gold set + scoring, so only the LangChain parts differ.
Run from rag-engine/ with the LangChain venv:
  .venv-lc\\Scripts\\python -m lc_pipeline.retrieval            (LangChain default: no nomic prefixes)
  .venv-lc\\Scripts\\python -m lc_pipeline.retrieval --prefix   (add search_document: / search_query:)
"""

from __future__ import annotations

import argparse
import time

from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_ollama import OllamaEmbeddings

from rag.embed_corpus import load_chunks
from rag.evaluate import CATEGORIES, load_gold, score, summarise


class PrefixedOllamaEmbeddings(OllamaEmbeddings):
    """nomic-embed-text was trained with 'search_document: ' / 'search_query: '. LangChain doesn't add them."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return super().embed_documents([f"search_document: {t}" for t in texts])

    def embed_query(self, text: str) -> list[float]:
        # NOT super().embed_query(): LangChain's embed_query calls self.embed_documents, which is OUR
        # method above -> the question got BOTH prefixes. Call the parent's embed_documents directly.
        return OllamaEmbeddings.embed_documents(self, [f"search_query: {text}"])[0]


def build(prefix: bool) -> InMemoryVectorStore:
    """Our chunks -> LangChain Documents -> embedded and stored in memory (brute force inside)."""
    embeddings = (PrefixedOllamaEmbeddings if prefix else OllamaEmbeddings)(model="nomic-embed-text")
    store = InMemoryVectorStore(embeddings)
    docs = [Document(page_content=c["text"], metadata=c["metadata"], id=c["chunk_id"])
            for c in load_chunks("recursive")]
    store.add_documents(docs)
    return store


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="lc_pipeline.retrieval")
    p.add_argument("--prefix", action="store_true", help="add nomic's prefixes (our code always does)")
    p.add_argument("-k", type=int, default=5)
    args = p.parse_args(argv)

    t = time.perf_counter()
    store = build(args.prefix)
    print(f"indexed {len(store.store)} chunks in {time.perf_counter() - t:.1f} s (prefix={args.prefix})")

    def current(d: Document) -> bool:            # same status filter as our --current-only
        return d.metadata["status"] == "current"

    rows = []
    for g in load_gold():
        hits = store.similarity_search_with_score(g["question"], k=args.k, filter=current)
        docs = [d.metadata["doc_id"] for d, _ in hits]
        rows.append({**g, "retrieved": docs, **score(docs, g["relevant"], g["avoid"])})

    answerable = [r for r in rows if r["relevant"]]
    print(f"\n{'category':18} {'n':>3} {'hit@5':>7} {'MRR':>6} {'P@5':>6}")
    for cat in CATEGORIES + ["ALL answerable"]:
        group = answerable if cat == "ALL answerable" else [r for r in answerable if r["category"] == cat]
        s = summarise(group)
        if s["n"]:
            print(f"{cat:18} {s['n']:>3} {s['hit']:>7.2f} {s['mrr']:>6.2f} {s['precision']:>6.2f}")
    print(f"\noutdated/contradicting doc in top {args.k}: {sum(r['avoid_hit'] for r in rows if r['avoid'])}/"
          f"{sum(1 for r in rows if r['avoid'])}")
    misses = [r for r in answerable if not r["hit"]]
    print(f"misses ({len(misses)}): {[r['id'] for r in misses]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())