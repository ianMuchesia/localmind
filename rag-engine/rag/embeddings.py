"""Embeddings: turn text into vectors with a LOCAL model (nomic-embed-text via Ollama)."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

import numpy as np

MODEL = os.environ.get("EMBED_MODEL", "nomic-embed-text")
OLLAMA = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434")

# nomic-embed-text was trained with task prefixes. Documents and questions get DIFFERENT
# prefixes; leaving them out makes retrieval worse.
DOC_PREFIX = "search_document: "
QUERY_PREFIX = "search_query: "


class EmbedError(RuntimeError):
    """Ollama is unreachable or returned something unexpected."""


def _post(texts: list[str], model: str, base_url: str, timeout: float) -> list[list[float]]:
    body = json.dumps({"model": model, "input": texts}).encode()
    req = urllib.request.Request(f"{base_url}/api/embed", data=body,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read())
    except (urllib.error.URLError, TimeoutError) as exc:
        raise EmbedError(f"Ollama embed call failed ({base_url}): {exc}") from exc
    vecs = data.get("embeddings") or []
    if len(vecs) != len(texts):
        raise EmbedError(f"asked for {len(texts)} embeddings, got {len(vecs)}")
    return vecs


def normalize(m: np.ndarray) -> np.ndarray:
    """Scale every row to length 1, so cosine similarity = a simple dot product."""
    norms = np.linalg.norm(m, axis=1, keepdims=True)
    return m / np.where(norms == 0, 1, norms)


def embed(texts: list[str], kind: str, model: str = MODEL, base_url: str = OLLAMA,
          batch: int = 32, timeout: float = 300) -> np.ndarray:
    """Embed texts as 'document' or 'query'. Returns a (len(texts), dims) float32 array."""
    if kind not in ("document", "query"):
        raise ValueError("kind must be 'document' or 'query'")
    prefix = DOC_PREFIX if kind == "document" else QUERY_PREFIX
    if "nomic" not in model:
        prefix = ""   # the prefixes are specific to nomic models
    vectors: list[list[float]] = []
    for i in range(0, len(texts), batch):
        vectors.extend(_post([prefix + t for t in texts[i:i + batch]], model, base_url, timeout))
    return normalize(np.asarray(vectors, dtype=np.float32))