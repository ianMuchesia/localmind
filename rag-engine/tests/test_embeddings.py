"""Embeddings client: prefixes, batching, normalisation, errors. No Ollama needed (the HTTP call is faked)."""

import numpy as np
import pytest

from rag import embeddings
from rag.embeddings import EmbedError, embed, normalize


@pytest.fixture
def fake_post(monkeypatch):
    """Replace the HTTP call: record what was sent, return one [len(text), 1, 0] vector per text."""
    calls: list[list[str]] = []

    def _fake(texts, model, base_url, timeout):
        calls.append(list(texts))
        return [[float(len(t)), 1.0, 0.0] for t in texts]

    monkeypatch.setattr(embeddings, "_post", _fake)
    return calls


def test_documents_and_queries_get_different_prefixes(fake_post):
    embed(["callback failed"], "document")
    embed(["why did callbacks fail?"], "query")
    assert fake_post[0] == ["search_document: callback failed"]
    assert fake_post[1] == ["search_query: why did callbacks fail?"]


def test_no_prefix_for_non_nomic_models(fake_post):
    embed(["hello"], "document", model="some-other-embedder")
    assert fake_post[0] == ["hello"]


def test_texts_are_sent_in_batches(fake_post):
    out = embed([f"t{i}" for i in range(70)], "document", batch=32)
    assert [len(c) for c in fake_post] == [32, 32, 6]
    assert out.shape == (70, 3) and out.dtype == np.float32


def test_vectors_have_length_one(fake_post):
    out = embed(["a", "longer text"], "document")
    assert np.allclose(np.linalg.norm(out, axis=1), 1.0)


def test_normalize_leaves_zero_vectors_alone():
    out = normalize(np.array([[3.0, 4.0], [0.0, 0.0]], dtype=np.float32))
    assert np.allclose(out[0], [0.6, 0.8]) and np.allclose(out[1], [0.0, 0.0])


def test_bad_kind_raises():
    with pytest.raises(ValueError):
        embed(["x"], "chunk")


def test_unreachable_ollama_gives_clear_error():
    with pytest.raises(EmbedError, match="Ollama embed call failed"):
        embed(["x"], "query", base_url="http://127.0.0.1:9", timeout=2)
