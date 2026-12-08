"""Ingestion: header parsing, cleaning, and the real corpus loads correctly."""

from pathlib import Path

import pytest

from rag.ingestion import IngestError, clean, load_corpus, parse_front_matter

CORPUS = Path(__file__).resolve().parents[2] / "synthetic-enterprise-data"

GOOD = "---\nid: X-1\ntitle: A title\ntype: runbook\nversion: 2\nupdated: 2026-01-01\nstatus: current\n---\n\n# A title\n\n## Steps\n\nDo it.\n"


def test_front_matter_split():
    meta, body = parse_front_matter(GOOD)
    assert meta["id"] == "X-1" and meta["version"] == "2"
    assert body.lstrip().startswith("# A title")


def test_windows_line_endings_are_accepted():
    meta, _ = parse_front_matter(GOOD.replace("\n", "\r\n"))
    assert meta["title"] == "A title"


@pytest.mark.parametrize("bad", ["no header at all", "---\nid: X\n", GOOD.replace("status: current\n", "")])
def test_bad_headers_raise(bad):
    with pytest.raises(IngestError):
        parse_front_matter(bad)


def test_clean_drops_title_line_and_extra_blank_lines():
    assert clean("# Title\n\n\n\n## A   \ntext  \n") == "## A\ntext"
    assert clean("\n# Title\n\n## A\ntext") == "## A\ntext"   # blank line first, as in real files


def test_real_corpus_has_100_docs_and_skips_readme():
    docs = load_corpus(CORPUS)
    assert len(docs) == 100
    assert not any(d.path.lower().endswith("readme.md") for d in docs)
    assert len({d.doc_id for d in docs}) == 100


def test_superseded_docs_are_marked():
    docs = {d.doc_id: d for d in load_corpus(CORPUS)}
    assert docs["API-012"].status == "superseded"   # old rate limit
    assert docs["API-011"].status == "current"
    assert docs["RUN-004"].status == "superseded"   # old kubectl restart


def test_supersedes_marks_the_old_doc():
    docs = {d.doc_id: d for d in load_corpus(CORPUS)}
    assert docs["POL-002"].supersedes == ("SUP-007",)
    assert docs["SUP-007"].status == "superseded"   # its own header still says current
    assert docs["POL-002"].status == "current"


def test_supersedes_unknown_id_is_an_error(tmp_path):
    folder = tmp_path / "documents"
    folder.mkdir()
    text = GOOD.replace("status: current\n", "status: current\nsupersedes: NOPE-1\n")
    (folder / "x.md").write_text(text, encoding="utf-8")
    with pytest.raises(IngestError, match="NOPE-1"):
        load_corpus(tmp_path)
