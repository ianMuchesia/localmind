"""BM25 keyword search and RRF fusion, with tiny hand-made texts."""

import pytest

from rag.bm25 import BM25, tokenize
from rag.hybrid import rrf

TEXTS = [
    "KP-4012 callback signature invalid",
    "KP-4021 duplicate callback already processed",
    "KP-4013 callback for unknown transaction",
    "how to restart redis safely",
]


def test_tokenize_splits_codes_into_words():
    assert tokenize("Error KP-4021: duplicate!") == ["error", "kp", "4021", "duplicate"]


def test_tokenize_drops_stop_words():
    assert tokenize("What does error KP-4021 mean?") == ["error", "kp", "4021", "mean"]


def test_exact_code_wins_over_look_alikes():
    got = BM25(TEXTS).top_k("what does KP-4021 mean?", k=3)
    assert got[0][0] == 1                       # the chunk that literally says 4021


def test_rare_word_weighs_more_than_common_word():
    bm = BM25(TEXTS)
    assert bm.idf["4021"] > bm.idf["callback"]  # 4021 in 1 chunk, callback in 3


def test_chunks_without_any_question_word_are_dropped():
    got = BM25(TEXTS).top_k("redis", k=10)
    assert [i for i, _ in got] == [3]


def test_rrf_rewards_chunks_found_by_both_lists():
    fused = rrf([[1, 2, 3], [3, 1, 4]], k=4)
    assert [i for i, _ in fused][:2] == [1, 3]   # in both lists, high in both
    assert fused[0][1] == pytest.approx(1 / 61 + 1 / 62)


def test_rrf_keeps_only_k():
    assert len(rrf([[1, 2, 3], [4, 5, 6]], k=2)) == 2
