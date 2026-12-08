"""Ingestion: read the synthetic corpus into Document objects."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, replace
from pathlib import Path

from .secrets_scan import redact

log = logging.getLogger(__name__)

# Only these folders are searched. The README lists the trap answers: never index it.
CORPUS_DIRS = ("documents", "incidents", "api-specifications")
REQUIRED_KEYS = ("id", "title", "type", "version", "updated", "status")


class IngestError(ValueError):
    """A file is missing its header or a required field."""


@dataclass(frozen=True)
class Document:
    doc_id: str
    title: str
    doc_type: str
    version: int
    updated: str
    status: str   # "current" or "superseded"
    path: str     # where the file is, for citations
    body: str  # the text, without the header
    supersedes: tuple[str, ...] = ()   # ids of older docs this one replaces (optional header field)
    
    
    
    def metadata(self) -> dict[str, str | int]:
        return {"doc_id": self.doc_id, "title": self.title, "type": self.doc_type,
                "version": self.version, "updated": self.updated, "status": self.status,
                "path": self.path}
        
        
        
        
def parse_front_matter(text: str) -> tuple[dict[str, str], str]:
    """Split '---\\nkey: value\\n---\\nbody' into (header dict, body)."""
    text = text.replace("\r\n", "\n")
    if not text.startswith("---\n"):
        raise IngestError("missing '---' header")
    end = text.find("\n---\n", 4)
    if end == -1:
        raise IngestError("header not closed with '---'")
    meta: dict[str, str] = {}
    for line in text[4:end].splitlines():
        if not line.strip():
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise IngestError(f"bad header line: {line!r}")
        meta[key.strip()] = value.strip()
    missing = [k for k in REQUIRED_KEYS if k not in meta]
    if missing:
        raise IngestError(f"header missing {', '.join(missing)}")
    return meta, text[end + len("\n---\n"):]





def clean(body: str) -> str:
    """Tidy whitespace and drop the '# Title' line (the title is already in the header)."""
    lines = [ln.rstrip() for ln in body.splitlines()]
    while lines and not lines[0]:      # skip empty lines at the top
        lines = lines[1:]
    if lines and lines[0].startswith("# "):
        lines = lines[1:]              # drop the big title line
    text = "\n".join(lines).strip()
    return re.sub(r"\n{3,}", "\n\n", text)




def load_document(path: Path, root: Path) -> Document:
    """Read one .md file and turn it into a Document."""
    try:
        meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
    except IngestError as exc:
        raise IngestError(f"{path.name}: {exc}") from exc
    body, rules = redact(clean(body))      # secrets never reach chunks, vectors or the DB
    if rules:                               # log which doc and which rule - never the secret itself
        log.warning("redacted secrets in %s (rules: %s)", meta["id"], ", ".join(rules))
    return Document(doc_id=meta["id"], title=meta["title"], doc_type=meta["type"],
                    version=int(meta["version"]), updated=meta["updated"], status=meta["status"],
                    path=path.relative_to(root).as_posix(), body=body,
                    supersedes=tuple(s.strip() for s in meta.get("supersedes", "").split(",") if s.strip()))


def load_corpus(root: Path) -> list[Document]:
    """All documents in the searchable folders, sorted by id. Duplicate ids are an error."""
    docs: list[Document] = []
    for folder in CORPUS_DIRS:
        for path in sorted((root / folder).rglob("*.md")):
            docs.append(load_document(path, root))
    seen: set[str] = set()
    for d in docs:
        if d.doc_id in seen:
            raise IngestError(f"duplicate document id {d.doc_id}")
        seen.add(d.doc_id)
    # A new doc says "supersedes: OLD-ID" -> the old one is marked superseded, whatever its own header says.
    # (People forget to update the old file; the author of the new doc knows what it replaces.)
    by_id = {d.doc_id: d for d in docs}
    for d in docs:
        for old in d.supersedes:
            if old not in by_id:
                raise IngestError(f"{d.doc_id} supersedes unknown document {old}")
            by_id[old] = replace(by_id[old], status="superseded")
    return sorted(by_id.values(), key=lambda d: d.doc_id)
