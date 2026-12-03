"""top_k: the brute-force ranking, checked with tiny hand-made vectors (no Ollama needed)."""

import numpy as np

from rag.search import top_k

# three unit vectors in 2-D: pointing right, up, and diagonally
VECTORS = np.array([[1.0, 0.0], [0.0, 1.0], [0.7071, 0.7071]], dtype=np.float32)


def test_best_match_comes_first():
    got = top_k(np.array([1.0, 0.0], dtype=np.float32), VECTORS, 3)
    assert [i for i, _ in got] == [0, 2, 1]          # right, diagonal, up
    assert np.isclose(got[0][1], 1.0) and np.isclose(got[2][1], 0.0)


def test_scores_are_sorted_high_to_low():
    got = top_k(np.array([0.6, 0.8], dtype=np.float32), VECTORS, 3)
    scores = [s for _, s in got]
    assert scores == sorted(scores, reverse=True)


def test_k_larger_than_corpus_returns_everything():
    assert len(top_k(np.array([0.0, 1.0], dtype=np.float32), VECTORS, 10)) == 3


def test_k_zero_or_empty_corpus_returns_nothing():
    q = np.array([1.0, 0.0], dtype=np.float32)
    assert top_k(q, VECTORS, 0) == []
    assert top_k(q, np.zeros((0, 2), dtype=np.float32), 5) == []
