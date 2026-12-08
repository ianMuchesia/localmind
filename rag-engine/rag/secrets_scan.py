"""Find secret-looking strings and replace them before anything is chunked, embedded or stored.

Simple regex rules, like gitleaks. A secret that reaches the index is in the chunks, the vector DB
and its backups - so we stop it at ingestion, not at the answer.
"""

from __future__ import annotations

import re

RULES: dict[str, re.Pattern[str]] = {
    # -----BEGIN RSA PRIVATE KEY----- ... -----END RSA PRIVATE KEY-----
    "private-key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S),
    # postgresql://user:PASSWORD@host  -> only the password part is replaced
    "url-password": re.compile(r"(?<=://)([^\s:/@]+):([^\s@]+)(?=@)"),
    # AWS access key id: AKIA + 16 capitals/digits
    "aws-key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    # password: hunter2xyz / api_key = "abc..."  -> only the value is replaced (8+ characters)
    "assignment": re.compile(r"(?i)\b(password|passwd|pwd|secret|api[_-]?key|token)\b(\s*[:=]\s*[\"']?)([^\s\"'`]{8,})"),
}


def redact(text: str) -> tuple[str, list[str]]:
    """Return (text with secrets replaced, names of the rules that fired). Never returns the secret."""
    found: list[str] = []
    for name, rule in RULES.items():
        if name == "url-password":
            new = rule.sub(lambda m: f"{m.group(1)}:[REDACTED:{name}]", text)
        elif name == "assignment":
            new = rule.sub(lambda m: f"{m.group(1)}{m.group(2)}[REDACTED:{name}]", text)
        else:
            new = rule.sub(f"[REDACTED:{name}]", text)
        if new != text:
            found.append(name)
            text = new
    return text, found