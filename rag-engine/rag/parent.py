"""Parent document retrieval: search with small pieces, but hand the model the WHOLE document.

Why: for request b12 search found RUN-014 "Switching on" (rank 1) but the piece with "Switching off" was rank 6,
and we send 5. The model then gave the only command it had seen: the opposite one.
"""

from __future__ import annotations

Found = list[tuple[str, float, str]]   # (doc id, score, text)


def whole_documents(found: Found, chunks: list[dict], doc_type: str = "runbook") -> Found:
    """Each found document of `doc_type` becomes ONE entry with all its pieces, in document order.
    It keeps the place and score of its best piece. Other documents stay as they are."""
    out, done = [], set()
    for doc_id, score, text in found:
        pieces = [c["text"] for c in chunks if c["doc_id"] == doc_id and c["metadata"]["type"] == doc_type]
        if not pieces:
            out.append((doc_id, score, text))
        elif doc_id not in done:
            out.append((doc_id, score, "\n\n".join(pieces)))
            done.add(doc_id)
    return out
