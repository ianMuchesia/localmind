"""Cut pages into pieces and keep the best ones (a fake embedder, no Ollama)."""

import numpy as np

import best_parts as b


def fake_embed(texts, kind):
    """Score of a piece = how often it says 'lag'."""
    if kind == "query":
        return np.array([[1.0]])
    return np.array([[float(t.count("lag"))] for t in texts])


def test_a_command_stays_with_the_line_that_explains_it():
    text = "\n".join(["x" * 780, "On CentOS, you can use:", "```", "sudo systemctl restart redis", "```", "After"])
    assert b.cut(text) == ["x" * 780, "On CentOS, you can use:\n```\nsudo systemctl restart redis\n```\nAfter"]


def test_a_long_code_block_is_never_cut():
    code = "```\n" + "\n".join(f"  - item {i}" for i in range(300)) + "\n```"
    assert b.cut("Use:\n" + code + "\nAfter") == ["Use:\n" + code, "After"]


def test_cut_loses_nothing():
    text = "\n".join(f"line {i} " + "word " * (i % 40) for i in range(200))
    assert "\n".join(b.cut(text)) == text
    assert b.cut("") == []


def test_the_best_pieces_fill_the_room(monkeypatch):
    monkeypatch.setattr(b, "embed", fake_embed)
    monkeypatch.setattr(b, "PIECE", 10)
    monkeypatch.setattr(b, "ROOM", 30)
    results = [{"url": "a", "text": "lag 1 aaaa\nadvert bbb\nlag lag cc"}, {"url": "b", "text": "nothing dd"},
               {"url": "c", "text": "lag lag lag"}]
    kept = b.best_parts("lag?", results)          # 11 + 10 characters fit; the next 10 would not
    assert [(r["url"], r["text"], r["score"]) for r in kept] == [("a", "lag lag cc", 2.0), ("c", "lag lag lag", 3.0)]


def test_no_results(monkeypatch):
    monkeypatch.setattr(b, "embed", fake_embed)
    assert b.best_parts("x", []) == []


def test_chosen_pieces_go_back_in_page_order(monkeypatch):
    monkeypatch.setattr(b, "embed", fake_embed)
    monkeypatch.setattr(b, "PIECE", 10)
    monkeypatch.setattr(b, "ROOM", 20)
    kept = b.best_parts("lag?", [{"url": "a", "text": "lag first.\nadvert bbb\nlag lag 2."}])
    assert kept[0]["text"] == "lag first.\n...\nlag lag 2."


def test_nothing_useful_below_the_minimum(monkeypatch):
    monkeypatch.setattr(b, "embed", lambda texts, kind: np.array([[1.0]] if kind == "query" else [[0.71]] * len(texts)))
    results = [{"url": "a", "text": "some page"}]
    assert b.best_parts("nonsense", results) == []
    assert len(b.best_parts("nonsense", results, minimum=0.71)) == 1        # exactly the minimum is enough
