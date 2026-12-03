"""rerank(): re-orders candidates by the reranker's score and keeps k. A fake reranker, so no PyTorch needed."""

from rag.rerank import rerank


class FakeReranker:
    """Scores a text by how many times it contains the word 'match'."""

    def scores(self, question: str, texts: list[str]) -> list[float]:
        return [float(t.count("match")) for t in texts]


CANDIDATES = [("A", 0.9, "nothing"), ("B", 0.8, "match match"), ("C", 0.7, "match")]


def test_reranker_order_replaces_search_order():
    got = rerank(FakeReranker(), "q", CANDIDATES, k=3)
    assert [d for d, _, _ in got] == ["B", "C", "A"]


def test_scores_become_reranker_scores_and_k_is_kept():
    got = rerank(FakeReranker(), "q", CANDIDATES, k=2)
    assert got == [("B", 2.0, "match match"), ("C", 1.0, "match")]


def test_no_candidates_gives_nothing():
    assert rerank(FakeReranker(), "q", [], k=5) == []
