"""Hybrid search: merge the keyword (BM25) list and the vector list with Reciprocal Rank Fusion.

A chunk earns 1 / (RRF_K + rank) from each list it is in. Only RANKS count: BM25 scores (e.g. 13.2)
and cosine scores (e.g. 0.61) are on different scales and can't be added.
"""

from __future__ import annotations

RRF_K = 60   # the usual value: stops rank 1 from winning by too much


def rrf(rankings: list[list[int]], k: int, rrf_k: int = RRF_K) -> list[tuple[int, float]]:
    """rankings = several lists of chunk indexes, best first -> (index, fused points), best k."""
    points: dict[int, float] = {}
    for ranking in rankings:
        for rank, idx in enumerate(ranking, start=1):
            points[idx] = points.get(idx, 0.0) + 1.0 / (rrf_k + rank)
    return sorted(points.items(), key=lambda p: p[1], reverse=True)[:k]