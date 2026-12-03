"""Ingestion: read the synthetic corpus into Document objects.

Each file looks like:

    ---
    id: INC-004
    title: Large callbacks failing with HTTP 502 at the ingress
    type: incident
    version: 1
    updated: 2026-02-17
    status: current
    ---
    # Title
    ## Section
    text...

The header becomes metadata (used for citations and filters); the rest is the body.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

# Only these folders are searchable. synthetic-enterprise-data/README.md lists the planted
# traps and answers, so it must never be indexed.
CORPUS_DIRS = ("documents", "incidents", "api-specifications")
REQUIRED_KEYS = ("id", "title", "type", "version", "updated", "status")


class IngestError(ValueError):
    """A corpus file is missing its header or a required field."""


@dataclass(frozen=True)
class Document:
    doc_id: str
    title: str
    doc_type: str
    version: int
    updated: str
    status: str  # "current" or "superseded"
    path: str  # relative to the corpus root (for citations)
    body: str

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
    """Normalise whitespace, drop the '# Title' line (the title is already metadata)."""
    lines = [ln.rstrip() for ln in body.splitlines()]
    while lines and not lines[0]:  # real files have a blank line after the header
        lines = lines[1:]
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    text = "\n".join(lines).strip()
    return re.sub(r"\n{3,}", "\n\n", text)


def load_document(path: Path, root: Path) -> Document:
    try:
        meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
    except IngestError as exc:
        raise IngestError(f"{path.name}: {exc}") from exc
    return Document(doc_id=meta["id"], title=meta["title"], doc_type=meta["type"],
                    version=int(meta["version"]), updated=meta["updated"], status=meta["status"],
                    path=path.relative_to(root).as_posix(), body=clean(body))


def load_corpus(root: Path) -> list[Document]:
    """All documents under the searchable folders, sorted by id. Duplicate ids are an error."""
    docs: list[Document] = []
    for folder in CORPUS_DIRS:
        for path in sorted((root / folder).rglob("*.md")):
            docs.append(load_document(path, root))
    seen: set[str] = set()
    for d in docs:
        if d.doc_id in seen:
            raise IngestError(f"duplicate document id {d.doc_id}")
        seen.add(d.doc_id)
    return sorted(docs, key=lambda d: d.doc_id)
