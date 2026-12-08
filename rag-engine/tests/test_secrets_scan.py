"""Secret scanner: catches fake secrets, keeps normal text, and the real corpus has none.

All secrets below are FAKE, made up for the test.
"""

import logging
from pathlib import Path

import pytest

from rag.ingestion import load_corpus
from rag.secrets_scan import redact

CORPUS = Path(__file__).resolve().parents[2] / "synthetic-enterprise-data"
FAKE_PW = "Zx9fake" + "Pass42"          # split so no scanner flags this test file as a leak


@pytest.mark.parametrize("text, rule", [
    (f"db password: {FAKE_PW}", "assignment"),
    (f'api_key = "{FAKE_PW}"', "assignment"),
    (f"DSN postgresql://app:{FAKE_PW}@db.internal:5432/kp", "url-password"),
    ("key AKIA" + "ABCDEFGHIJKLMNOP", "aws-key"),
    ("-----BEGIN RSA PRIVATE KEY-----\nMIIfake\n-----END RSA PRIVATE KEY-----", "private-key"),
])
def test_fake_secrets_are_redacted(text, rule):
    clean, rules = redact(text)
    assert rule in rules
    assert "[REDACTED:" in clean
    assert FAKE_PW not in clean and "AKIAABCD" not in clean and "MIIfake" not in clean


def test_only_the_value_is_replaced():
    assert redact(f"password: {FAKE_PW}")[0] == "password: [REDACTED:assignment]"
    assert redact(f"postgresql://app:{FAKE_PW}@db")[0] == "postgresql://app:[REDACTED:url-password]@db"


@pytest.mark.parametrize("text", [
    "Secrets are stored in Vault and never written in documents.",
    'Success returns {"access_token": "...", "expires_in": 3600}.',
    "Send the header Authorization: Bearer <token>.",
    "The token is valid for 60 minutes.",
])
def test_normal_text_is_untouched(text):
    assert redact(text) == (text, [])


def test_real_corpus_has_no_secrets():
    """False-positive check: our docs only talk ABOUT secrets, so nothing should be redacted."""
    assert not any("[REDACTED:" in d.body for d in load_corpus(CORPUS))


def test_ingestion_redacts_and_logs_doc_id_not_secret(tmp_path, caplog):
    folder = tmp_path / "documents"
    folder.mkdir()
    (folder / "x.md").write_text(
        "---\nid: X-1\ntitle: T\ntype: runbook\nversion: 1\nupdated: 2026-01-01\nstatus: current\n---\n"
        f"# T\n\nConnect with password: {FAKE_PW}\n", encoding="utf-8")
    with caplog.at_level(logging.WARNING):
        doc = load_corpus(tmp_path)[0]
    assert FAKE_PW not in doc.body
    assert "X-1" in caplog.text and FAKE_PW not in caplog.text
