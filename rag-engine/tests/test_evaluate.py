"""Evaluation: per-question metrics, and the gold set itself is valid (no typos in doc ids)."""

from pathlib import Path

import pytest

from rag.evaluate import GOLD, load_gold, score
from rag.ingestion import load_corpus


def test_first_result_correct():
    s = score(["A", "B", "C"], relevant=["A"], avoid=[])
    assert s["hit"] and s["rr"] == 1.0 and s["precision"] == pytest.approx(1 / 3)


def test_correct_doc_at_rank_two_gives_half():
    assert score(["X", "A", "A"], relevant=["A"], avoid=[])["rr"] == 0.5


def test_precision_counts_every_chunk_from_a_relevant_doc():
    assert score(["A", "A", "X", "B"], relevant=["A", "B"], avoid=[])["precision"] == 0.75


def test_miss_gives_zero():
    s = score(["X", "Y"], relevant=["A"], avoid=[])
    assert not s["hit"] and s["rr"] == 0.0 and s["precision"] == 0.0


def test_avoid_doc_is_flagged():
    assert score(["OLD", "NEW"], relevant=["NEW"], avoid=["OLD"])["avoid_hit"]
    assert not score(["NEW"], relevant=["NEW"], avoid=["OLD"])["avoid_hit"]


def test_gold_set_is_valid():
    gold = load_gold()
    ids = [g["id"] for g in gold]
    assert len(ids) == len(set(ids)) == 40
    known = {d.doc_id for d in load_corpus(GOLD.parents[1])}
    for g in gold:
        assert set(g) == {"id", "category", "question", "relevant", "avoid"}, g["id"]
        unknown = (set(g["relevant"]) | set(g["avoid"])) - known
        assert not unknown, f"{g['id']} names docs that don't exist: {unknown}"
        assert g["relevant"] or g["category"] == "missing", g["id"]


def test_gold_file_is_outside_the_indexed_folders():
    assert Path(GOLD).parent.name == "evaluation-dataset"
