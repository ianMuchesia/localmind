"""Chunking: sizes, overlap, headings and metadata. Uses small fake documents."""

import pytest

from rag.chunking import (_windows, chunk_corpus, fixed_chunks, merge_small, recursive_chunks,
                          split_sections)
from rag.ingestion import Document


def _doc(body: str, doc_id: str = "T-1") -> Document:
    return Document(doc_id=doc_id, title="Test doc", doc_type="runbook", version=1,
                    updated="2026-01-01", status="current", path="x.md", body=body)


def _numbered(n: int, prefix: str = "w") -> str:
    return " ".join(f"{prefix}{i}" for i in range(n))


# ---------------------------------------------------------------- fixed


def test_windows_overlap_and_cover_everything():
    words = [str(i) for i in range(10)]
    wins = _windows(words, size=4, overlap=1)
    assert wins[0] == ["0", "1", "2", "3"]
    assert wins[1][0] == "3"                      # 1 word shared with the previous window
    assert wins[-1][-1] == "9"                    # nothing lost at the end


def test_windows_reject_bad_settings():
    with pytest.raises(ValueError):
        _windows(["a"], size=5, overlap=5)


def test_fixed_chunks_have_context_line_and_ids():
    chunks = fixed_chunks(_doc(_numbered(450)), size=200, overlap=30)
    assert [c.chunk_id for c in chunks] == ["T-1#0", "T-1#1", "T-1#2"]
    assert chunks[0].text.startswith("T-1 Test doc\n")
    assert chunks[0].section == ""
    assert chunks[0].metadata["status"] == "current"


# ---------------------------------------------------------------- recursive


def test_split_sections_by_heading():
    body = "intro line\n\n## Summary\nshort summary\n\n## Fix\nthe fix"
    assert split_sections(body) == [("", "intro line"), ("Summary", "short summary"), ("Fix", "the fix")]


def test_tiny_section_is_merged_into_the_next():
    secs = [("", "Severity: SEV-2"), ("Summary", _numbered(50))]
    merged = merge_small(secs, min_words=40)
    assert len(merged) == 1
    assert merged[0][0] == "Summary"
    assert merged[0][1].startswith("Severity: SEV-2")


def test_short_sections_become_one_chunk_each_with_heading():
    body = f"## Summary\n{_numbered(60, 's')}\n\n## Root cause\n{_numbered(60, 'r')}"
    chunks = recursive_chunks(_doc(body))
    assert [c.section for c in chunks] == ["Summary", "Root cause"]
    assert chunks[1].text.startswith("T-1 Test doc > Root cause\n")
    assert "r0" in chunks[1].text and "s0" not in chunks[1].text   # no mixing of sections


def test_long_section_is_split_at_paragraphs_with_overlap():
    paras = "\n\n".join(_numbered(80, f"p{k}_") for k in range(4))   # 4 paragraphs x 80 words
    chunks = recursive_chunks(_doc(f"## Timeline\n{paras}"), max_words=200, overlap=30)
    assert len(chunks) >= 2
    assert all(c.section == "Timeline" for c in chunks)
    content = [c.text.split("\n", 1)[1] for c in chunks]
    assert all(len(t.split()) <= 200 for t in content)
    tail = content[0].split()[-30:]
    assert content[1].split()[:30] == tail                 # overlap carried into the next piece


def test_one_giant_sentence_still_respects_the_limit():
    chunks = recursive_chunks(_doc(f"## Notes\n{_numbered(700)}"), max_words=200, overlap=30)
    assert all(len(c.text.split("\n", 1)[1].split()) <= 200 for c in chunks)
    joined = " ".join(c.text for c in chunks)
    assert "w0" in joined and "w699" in joined             # nothing lost


def test_unknown_strategy_raises():
    with pytest.raises(ValueError):
        chunk_corpus([_doc("x")], "semantic")


def test_chunk_ids_unique_across_corpus():
    docs = [_doc(f"## A\n{_numbered(300)}", "D-1"), _doc(f"## A\n{_numbered(300)}", "D-2")]
    for name in ("fixed", "recursive"):
        ids = [c.chunk_id for c in chunk_corpus(docs, name)]
        assert len(ids) == len(set(ids))
