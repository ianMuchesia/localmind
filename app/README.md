# app

The LOCALMIND API (FastAPI). It gives our agent the same shape as an OpenAI chat model, so a chat page can call it.

**Status:** works on Windows (6.2, 24 Dec 2026). See [PROGRESS.md](../PROGRESS.md).

```
client -> [LOCALMIND_API_KEY] -> app -> our state machine -> [LLM_GATEWAY_KEY] -> LiteLLM -> Ollama
                                             |
                                          Postgres (saved runs, and which run belongs to which chat)
```

| File | Job |
|---|---|
| `main.py` | creates the app, puts the key on every `/v1` address |
| `api/auth.py` | checks the key |
| `api/chat.py` | `/v1/chat/completions` and `/v1/models`, normal and streamed |
| `services/agent.py` | runs the engine in a thread and reports each step |
| `services/conversations.py` | finds the run of a chat that waits for an answer |

## Run (Windows cmd, from the repo folder)

Needs Ollama, `localmind-pg`, `localmind-searxng`, and the Phase 6 names of `.env.example` in `.env`.

```
platform-gateway\litellm\start.cmd
platform-gateway\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --env-file .env
```

Each one needs its own window. Send `Authorization: Bearer <LOCALMIND_API_KEY>`, and `X-Conversation-Id` to continue a chat.

## Test

```
platform-gateway\.venv\Scripts\python -X utf8 -m pytest -q app/tests
```

No model is needed. The database tests are skipped when Postgres is off.

## When it fails

| You see | Reason |
|---|---|
| `LOCALMIND_API_KEY is missing` | the key is not in `.env`, or `--env-file .env` was left out |
| 401 `missing or wrong key` | our app refused the caller |
| `LiteLLM chat failed ... 401` | LiteLLM refused our app: `LLM_GATEWAY_KEY` is not the same as `LITELLM_MASTER_KEY` |
| `error while attempting to bind` (10048) | an old uvicorn still holds port 8000 |
| `The run failed: OperationalError` | Postgres is off |

uvicorn reads `.env` only when it starts, so restart it after a change.
