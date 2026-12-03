"""pgvector store. Pure helpers always run; DB tests need the localmind-pg container (else skipped)."""

import numpy as np
import pytest

psycopg = pytest.importorskip("psycopg")

from rag.pg_store import DSN, build, search, to_pg  # noqa: E402

VECTORS = np.array([[1.0, 0.0], [0.0, 1.0], [0.7071, 0.7071]], dtype=np.float32)


def _chunk(cid: str, status: str) -> dict:
    meta = {"doc_id": cid.split("#")[0], "title": "t", "type": "api", "version": 1,
            "updated": "2026-01-01", "status": status, "path": "x.md"}
    return {"chunk_id": cid, "doc_id": meta["doc_id"], "section": "s", "text": f"text of {cid}",
            "metadata": meta}


CHUNKS = [_chunk("A#0", "superseded"), _chunk("B#0", "current"), _chunk("C#0", "current")]


def test_to_pg_writes_pgvector_text_format():
    assert to_pg(np.array([0.5, -1.0, 0.25], dtype=np.float32)) == "[0.5,-1,0.25]"


@pytest.fixture
def conn():
    try:
        c = psycopg.connect(DSN, connect_timeout=3)
    except psycopg.OperationalError:
        pytest.skip("localmind-pg not reachable (docker start localmind-pg)")
    yield c
    c.execute("DROP TABLE IF EXISTS chunks_pytest")
    c.commit()
    c.close()


@pytest.mark.parametrize("index", ["none", "hnsw"])
def test_best_match_first_and_score_is_cosine(conn, index):
    build(conn, "pytest", VECTORS, CHUNKS, index=index)
    hits = search(conn, "pytest", np.array([1.0, 0.0], dtype=np.float32), k=3)
    assert [h["chunk_id"] for h in hits] == ["A#0", "C#0", "B#0"]
    assert hits[0]["score"] == pytest.approx(1.0, abs=1e-4)
    assert hits[1]["score"] == pytest.approx(0.7071, abs=1e-3)


def test_current_only_skips_superseded(conn):
    build(conn, "pytest", VECTORS, CHUNKS)
    hits = search(conn, "pytest", np.array([1.0, 0.0], dtype=np.float32), k=3, current_only=True)
    assert [h["chunk_id"] for h in hits] == ["C#0", "B#0"]


def test_rebuild_replaces_instead_of_doubling(conn):
    build(conn, "pytest", VECTORS, CHUNKS)
    build(conn, "pytest", VECTORS, CHUNKS)
    assert conn.execute("SELECT count(*) FROM chunks_pytest").fetchone()[0] == 3
