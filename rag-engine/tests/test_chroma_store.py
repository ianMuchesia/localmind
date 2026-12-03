"""Chroma store with tiny hand-made vectors in a temp folder (no Ollama needed)."""

import numpy as np
import pytest

pytest.importorskip("chromadb")  # Chroma install is paused (slow download); pgvector first

from rag.chroma_store import build_collection, open_client, query

VECTORS = np.array([[1.0, 0.0], [0.0, 1.0], [0.7071, 0.7071]], dtype=np.float32)


def _chunk(cid: str, status: str) -> dict:
    meta = {"doc_id": cid.split("#")[0], "title": "t", "type": "api", "version": 1,
            "updated": "2026-01-01", "status": status, "path": "x.md"}
    return {"chunk_id": cid, "section": "s", "text": f"text of {cid}", "metadata": meta}


CHUNKS = [_chunk("A#0", "superseded"), _chunk("B#0", "current"), _chunk("C#0", "current")]


@pytest.fixture
def col(tmp_path):
    return build_collection(open_client(tmp_path / "chroma"), "test", VECTORS, CHUNKS)


def test_all_chunks_are_stored(col):
    assert col.count() == 3


def test_best_match_first_and_score_is_cosine(col):
    hits = query(col, np.array([1.0, 0.0], dtype=np.float32), k=3)
    assert [h["chunk_id"] for h in hits] == ["A#0", "C#0", "B#0"]
    assert hits[0]["score"] == pytest.approx(1.0, abs=1e-4)
    assert hits[1]["score"] == pytest.approx(0.7071, abs=1e-3)


def test_current_only_skips_superseded(col):
    hits = query(col, np.array([1.0, 0.0], dtype=np.float32), k=3, current_only=True)
    assert [h["chunk_id"] for h in hits] == ["C#0", "B#0"]


def test_rebuild_replaces_instead_of_doubling(tmp_path):
    client = open_client(tmp_path / "chroma")
    build_collection(client, "test", VECTORS, CHUNKS)
    assert build_collection(client, "test", VECTORS, CHUNKS).count() == 3
