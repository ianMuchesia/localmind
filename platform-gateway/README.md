# platform-gateway

Phase 6 — LiteLLM gateway, LibreChat UI, Traefik

**Status:** 6.1 LiteLLM works on Windows (`litellm/start.cmd`, then `litellm/ask.py "question"`). It needs `litellm/.env` with `LITELLM_MASTER_KEY=`, and `litellm[proxy]` 1.115.0 in `platform-gateway/.venv`. Our agent calls the model through it since 6.2. LibreChat and Traefik: not started. See [PROGRESS.md](../PROGRESS.md).
