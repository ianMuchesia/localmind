"""pgvector store: the SAME vectors inside PostgreSQL (one row per chunk, a vector column).

Run from rag-engine/:
  python -m rag.pg_store build --strategy recursive [--index none|hnsw|ivfflat]
  python -m rag.pg_store search "what is the API rate limit per minute?" [--current-only] [--explain]
  python -m rag.pg_store compare [--force-index] [--probes 1]
"""

from __future__ import annotations

import argparse
import os
import sys
import time

import numpy as np
import psycopg

from .embed_corpus import load_embeddings
from .embeddings import EmbedError, embed
from .search import top_k

# Local test DB only (container localmind-pg). Override with the PG_DSN environment variable.
DSN = os.environ.get("PG_DSN", "postgresql://localmind:localmind@127.0.0.1:5440/localmind")
QUESTIONS = [
    "why are payment callbacks rejected as invalid?",
    "what does error KP-4021 mean?",
    "what is the API rate limit per minute?",
    "how do I restart the callback worker?",
    "how long before an idle session is logged out?",
]

SEARCH_SQL = """
SELECT chunk_id, section, status, content, 1 - (embedding <=> %(q)s::vector) AS score
FROM {table} {where}
ORDER BY embedding <=> %(q)s::vector
LIMIT %(k)s
"""


def to_pg(v: np.ndarray) -> str:
    """pgvector reads a vector as text: '[0.1,0.2,...]'."""
    return "[" + ",".join(f"{x:.7g}" for x in v) + "]"


def table(strategy: str) -> str:
    # strategy comes from argparse choices (or tests), never from user text -> safe in SQL
    return f"chunks_{strategy}"


def build(conn: psycopg.Connection, strategy: str, vectors: np.ndarray, chunks: list[dict],
          index: str = "none", lists: int = 14) -> None:
    """Drop + recreate the table, insert one row per chunk, then build the chosen index."""
    t = table(strategy)
    with conn.cursor() as cur:
        cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
        cur.execute(f"DROP TABLE IF EXISTS {t}")
        cur.execute(f"""CREATE TABLE {t} (
            chunk_id text PRIMARY KEY, doc_id text NOT NULL, section text NOT NULL,
            status text NOT NULL, doc_type text NOT NULL, version int NOT NULL,
            path text NOT NULL, content text NOT NULL,
            embedding vector({vectors.shape[1]}) NOT NULL)""")
        cur.executemany(
            f"INSERT INTO {t} VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::vector)",
            [(c["chunk_id"], c["doc_id"], c["section"], c["metadata"]["status"],
              c["metadata"]["type"], c["metadata"]["version"], c["metadata"]["path"],
              c["text"], to_pg(v)) for c, v in zip(chunks, vectors)])
        cur.execute(f"CREATE INDEX ON {t} (status)")      # normal B-tree, for the filter
        if index == "hnsw":
            cur.execute(f"CREATE INDEX ON {t} USING hnsw (embedding vector_cosine_ops)")
        elif index == "ivfflat":
            cur.execute(f"CREATE INDEX ON {t} USING ivfflat (embedding vector_cosine_ops) "
                        f"WITH (lists = {int(lists)})")
    conn.commit()


def search(conn: psycopg.Connection, strategy: str, qvec: np.ndarray, k: int = 5,
           current_only: bool = False) -> list[dict]:
    """Best first, as dicts: chunk_id, section, status, content, score."""
    sql = SEARCH_SQL.format(table=table(strategy),
                            where="WHERE status = 'current'" if current_only else "")
    with conn.cursor() as cur:
        cur.execute(sql, {"q": to_pg(qvec), "k": k})
        cols = [d.name for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]


def explain(conn: psycopg.Connection, strategy: str, qvec: np.ndarray, k: int,
            current_only: bool) -> list[str]:
    """Postgres's own report: which index it used and how long each step took."""
    sql = SEARCH_SQL.format(table=table(strategy),
                            where="WHERE status = 'current'" if current_only else "")
    rows = conn.execute("EXPLAIN ANALYZE " + sql, {"q": to_pg(qvec), "k": k}).fetchall()
    return [r[0] for r in rows]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="pg_store")
    p.add_argument("command", choices=["build", "search", "compare"])
    p.add_argument("question", nargs="?", default="")
    p.add_argument("--strategy", default="recursive", choices=["fixed", "recursive"])
    p.add_argument("-k", type=int, default=5)
    p.add_argument("--index", default="none", choices=["none", "hnsw", "ivfflat"])
    p.add_argument("--lists", type=int, default=14, help="ivfflat: number of sections (k-means)")
    p.add_argument("--probes", type=int, default=1, help="ivfflat: sections checked per search")
    p.add_argument("--current-only", action="store_true", help="skip superseded documents")
    p.add_argument("--force-index", action="store_true",
                   help="forbid full-table scans (Postgres skips indexes on tiny tables)")
    p.add_argument("--explain", action="store_true", help="print Postgres's query plan")
    args = p.parse_args(argv)

    try:
        conn = psycopg.connect(DSN, connect_timeout=5)
    except psycopg.OperationalError as exc:
        print(f"cannot reach Postgres at {DSN.split('@')[-1]} ({exc})\n"
              f"Is the container running?  docker start localmind-pg", file=sys.stderr)
        return 1

    with conn:
        conn.execute(f"SET ivfflat.probes = {int(args.probes)}")
        if args.force_index:
            conn.execute("SET enable_seqscan = off")

        if args.command == "build":
            vectors, chunks = load_embeddings(args.strategy)
            t0 = time.perf_counter()
            build(conn, args.strategy, vectors, chunks, args.index, args.lists)
            size = conn.execute("SELECT pg_size_pretty(pg_total_relation_size(%s))",
                                (table(args.strategy),)).fetchone()[0]
            print(f"built {table(args.strategy)}: {len(chunks)} rows, index={args.index}, "
                  f"{time.perf_counter() - t0:.2f} s, table+indexes = {size}")
            return 0

        try:
            if args.command == "search":
                if not args.question:
                    p.error("search needs a question")
                q = embed([args.question], "query")[0]
                t0 = time.perf_counter()
                hits = search(conn, args.strategy, q, args.k, args.current_only)
                print(f"\n{args.question!r}  (current_only={args.current_only})  "
                      f"postgres query: {(time.perf_counter() - t0) * 1000:.2f} ms\n")
                for r, h in enumerate(hits, start=1):
                    tag = "" if h["status"] == "current" else "  [SUPERSEDED]"
                    first = h["content"].split("\n", 1)[-1].replace("\n", " ")[:110]
                    print(f"{r}. {h['score']:.3f}  {h['chunk_id']:10} {h['section'][:30]!r}{tag}\n   {first}")
                if args.explain:
                    print("\n--- EXPLAIN ANALYZE ---")
                    print("\n".join(explain(conn, args.strategy, q, args.k, args.current_only)))
                return 0

            # compare: recall@k of Postgres vs our exact brute force
            vectors, chunks = load_embeddings(args.strategy)
            qvecs = embed(QUESTIONS, "query")
            recalls = []
            for question, q in zip(QUESTIONS, qvecs):
                brute = [chunks[i]["chunk_id"] for i, _ in top_k(q, vectors, args.k)]
                pg = [h["chunk_id"] for h in search(conn, args.strategy, q, args.k)]
                recalls.append(len(set(brute) & set(pg)) / args.k)
                print(f"recall {recalls[-1]:.1f}  {question}\n      brute: {brute}\n      pg:    {pg}")
            print(f"\nmean recall@{args.k} = {sum(recalls) / len(recalls):.2f} "
                  f"(1.00 = found every true top-{args.k} chunk)")
            return 0
        except EmbedError as exc:
            print(f"failed: {exc}", file=sys.stderr)
            return 1


if __name__ == "__main__":
    sys.exit(main())