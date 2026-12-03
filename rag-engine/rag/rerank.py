"""Reranking: a cross-encoder reads the question and each candidate chunk TOGETHER and re-scores it.

The search (bi-encoder) finds ~20 candidates fast; the reranker re-orders them; we keep the top k.
"""

from __future__ import annotations

from typing import Protocol

MODELS = {
    "minilm": "cross-encoder/ms-marco-MiniLM-L-6-v2",           # English, ~22M params (tax project)
    "mmarco": "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1",     # multilingual, ~118M params (tax project)
}


class Reranker(Protocol):
    def scores(self, question: str, texts: list[str]) -> list[float]: ...


class CrossEncoderReranker:
    """Local sentence-transformers cross-encoder (needs PyTorch)."""

    def __init__(self, name: str = "minilm") -> None:
        from sentence_transformers import CrossEncoder   # heavy import: only when reranking is used
        self.name = name
        self.model = CrossEncoder(MODELS[name])

    def scores(self, question: str, texts: list[str]) -> list[float]:
        return [float(s) for s in self.model.predict([(question, t) for t in texts])]


def rerank(reranker: Reranker, question: str, candidates: list[tuple[str, float, str]],
           k: int) -> list[tuple[str, float, str]]:
    """candidates = [(doc_id, search_score, text)] -> the best k by the RERANKER's score."""
    if not candidates:
        return []
    new = reranker.scores(question, [text for _, _, text in candidates])
    order = sorted(range(len(candidates)), key=lambda i: new[i], reverse=True)
    return [(candidates[i][0], new[i], candidates[i][2]) for i in order[:k]]