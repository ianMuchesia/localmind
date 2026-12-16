"""Service catalogue: the systems our docs know about (source: ARCH-001 system overview), plus error codes.

A request is SPECIFIC if it names one of them. Plain code, no model: instant and the same answer every time.
If a request names a system that is not here, our docs can't help with it anyway.
"""

from __future__ import annotations

import re

# name -> other ways people write it. Taken from ARCH-001 (services + shared building blocks), not from the exam.
CATALOGUE: dict[str, tuple[str, ...]] = {
    "api-gateway": ("gateway",),
    "auth-service": ("login", "OTP"),
    "payments-service": (),
    "wallet-service": (),
    "partner-connector": (),
    "PartnerNet": (),
    "callback-receiver": (),
    "callback-worker": (),
    "notification-service": ("push notification",),
    "pending-sweeper": ("sweeper",),
    "PostgreSQL": ("postgres", "database"),
    "read replica": ("replica",),
    "Redis": (),
    "RabbitMQ": ("queue",),
    "Grafana": (),
    "Kubernetes": ("prod-ke-1", "kp-core"),
}
ERROR_CODE = re.compile(r"\bKP-\d{4}\b|\bHTTP \d{3}\b", re.IGNORECASE)   # our codes (API-010) and HTTP status


def _norm(text: str) -> str:
    return " " + re.sub(r"[^a-z0-9]+", " ", text.lower()) + " "      # "callback-worker" = "callback worker"


_NAMES = {_norm(alias): name for name, aliases in CATALOGUE.items() for alias in (name, *aliases)}


def named_systems(request: str) -> list[str]:
    """Catalogue systems and error codes the request names, e.g. ['PartnerNet', 'KP-4012']."""
    text = _norm(request)
    found = [name for alias, name in _NAMES.items() if alias in text]
    found += [m.upper() for m in ERROR_CODE.findall(request)]
    return list(dict.fromkeys(found))
