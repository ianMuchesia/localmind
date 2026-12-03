"""Chunking: cut each Document into pieces small enough for one clear embedding."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .ingestion import Document

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class Chunk:
    chunk_id: str   # "INC-004#2" = document INC-004, piece number 2
    doc_id: str
    section: str    # heading it came from, e.g. "Root cause" ("" for fixed chunks)
    text: str       # context line + content: THIS is what gets embedded
    n_words: int
    strategy: str   # "fixed" or "recursive"
    metadata: dict[str, str | int] = field(default_factory=dict)
    
    
    
    
def _words(text: str) -> list[str]:
    return text.split()


def _windows(words: list[str], size: int, overlap: int) -> list[list[str]]:
    """Sliding windows of `size` words; each starts `size - overlap` after the previous."""
    if size <= 0 or not 0 <= overlap < size:
        raise ValueError("need size > 0 and 0 <= overlap < size")
    if not words:
        return []
    step = size - overlap
    out = []
    for start in range(0, len(words), step):
        out.append(words[start:start + size])
        if start + size >= len(words):
            break
    return out


def _make(doc: Document, n: int, section: str, content: str, strategy: str) -> Chunk:
    """Build one Chunk: put the context line on top of the content."""
    context = f"{doc.doc_id} {doc.title}" + (f" > {section}" if section else "")
    text = f"{context}\n{content}"
    return Chunk(chunk_id=f"{doc.doc_id}#{n}", doc_id=doc.doc_id, section=section, text=text,
                 n_words=len(_words(text)), strategy=strategy, metadata=doc.metadata())


def fixed_chunks(doc: Document, size: int = 200, overlap: int = 30) -> list[Chunk]:
    pieces = _windows(_words(doc.body), size, overlap)
    return [_make(doc, i, "", " ".join(p), "fixed") for i, p in enumerate(pieces)]




def split_sections(body: str) -> list[tuple[str, str]]:
    """Step 1: [(heading, text)] cut at '## ' lines. Text before the first heading gets heading ''."""
    sections: list[tuple[str, str]] = []
    heading, buf = "", []
    for line in body.splitlines():
        if line.startswith("## "):
            if "\n".join(buf).strip():
                sections.append((heading, "\n".join(buf).strip()))
            heading, buf = line[3:].strip(), []
        else:
            buf.append(line)
    if "\n".join(buf).strip():
        sections.append((heading, "\n".join(buf).strip()))
    return sections


def merge_small(sections: list[tuple[str, str]], min_words: int) -> list[tuple[str, str]]:
    """Step 2: a tiny section is glued in front of the next one (keeps the next one's heading)."""
    out: list[tuple[str, str]] = []
    carry = ""
    for heading, text in sections:
        if carry:
            text = f"{carry}\n\n{text}"
            carry = ""
        if len(_words(text)) < min_words:
            carry = text if not heading else f"{heading}: {text}"
            continue
        out.append((heading, text))
    if carry:  # tiny LAST section: attach to the previous one
        if out:
            h, t = out[-1]
            out[-1] = (h, f"{t}\n\n{carry}")
        else:
            out.append(("", carry))
    return out



def _units(text: str, max_words: int) -> list[str]:
    """Step 4: break text into units no bigger than max_words: paragraphs, else sentences, else windows."""
    units: list[str] = []
    for para in [p.strip() for p in text.split("\n\n") if p.strip()]:
        if len(_words(para)) <= max_words:
            units.append(para)
            continue
        for sent in _SENTENCE_END.split(para):
            if len(_words(sent)) <= max_words:
                units.append(sent)
            else:
                units.extend(" ".join(w) for w in _windows(_words(sent), max_words, 0))
    return units


def _pack(units: list[str], max_words: int, overlap: int) -> list[str]:
    """Step 5: fill bags with whole units; each new bag starts with the last `overlap` words of the previous."""
    pieces: list[str] = []
    current: list[str] = []
    for unit in units:
        candidate = current + [unit]
        if current and len(_words("\n\n".join(candidate))) > max_words:
            pieces.append("\n\n".join(current))
            tail = " ".join(_words(pieces[-1])[-overlap:]) if overlap else ""
            current = [tail, unit] if tail else [unit]
        else:
            current = candidate
    if current:
        pieces.append("\n\n".join(current))
    return pieces


def recursive_chunks(doc: Document, max_words: int = 200, overlap: int = 30,
                     min_words: int = 40) -> list[Chunk]:
    """Steps 1-6 together."""
    if max_words <= overlap:
        raise ValueError("max_words must be larger than overlap")
    budget = max_words - overlap   # leave room for the overlap tail
    chunks: list[Chunk] = []
    for heading, text in merge_small(split_sections(doc.body), min_words):
        if len(_words(text)) <= max_words:
            pieces = [text]                                   # fits: keep the section whole
        else:
            pieces = _pack(_units(text, budget), budget, overlap)   # too big: cut it
        for piece in pieces:
            chunks.append(_make(doc, len(chunks), heading, piece, "recursive"))
    return chunks






STRATEGIES = {"fixed": fixed_chunks, "recursive": recursive_chunks}


def chunk_corpus(docs: list[Document], strategy: str, **kwargs: int) -> list[Chunk]:
    """Chunk every document with one strategy."""
    if strategy not in STRATEGIES:
        raise ValueError(f"unknown strategy {strategy!r} (have: {', '.join(STRATEGIES)})")
    fn = STRATEGIES[strategy]
    return [c for d in docs for c in fn(d, **kwargs)]