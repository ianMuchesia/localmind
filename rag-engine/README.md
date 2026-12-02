# rag-engine

Phase 3 — Ingestion, chunking, local embeddings, ChromaDB/FAISS, reranking, evaluation.

**Status:** 🟡 in progress — 3.1 corpus ✅ ([synthetic-enterprise-data](../synthetic-enterprise-data/)), 3.2 ingestion + chunking.

## Layout

```
rag/
  ingestion.py    read the corpus (header -> metadata, body cleaned; README never indexed)
  chunking.py     two strategies: fixed (+overlap) and recursive (headings -> paragraphs -> sentences)
  chunk_stats.py  python -m rag.chunk_stats : statistics + example + JSONL in data/ (git-ignored)
tests/            pytest, no network needed
```

## Run (from this folder, with the benchmarks venv)

```bash
# Windows
..\inference-lab\benchmarks\.venv\Scripts\python -m pytest -v
..\inference-lab\benchmarks\.venv\Scripts\python -m rag.chunk_stats --show INC-004
# Linux
../inference-lab/benchmarks/.venv/bin/python -m pytest -v
```
