"""One key for the whole API. No key, no answer."""
import os
import secrets

from fastapi import Header, HTTPException

KEY = os.environ.get("LOCALMIND_API_KEY", "")
if not KEY:
    raise RuntimeError("LOCALMIND_API_KEY is missing: put it in .env")


def check_key(authorization: str = Header("")) -> None:
    if not secrets.compare_digest(authorization.encode(), f"Bearer {KEY}".encode()):
        raise HTTPException(401, "missing or wrong key")