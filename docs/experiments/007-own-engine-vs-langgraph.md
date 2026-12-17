# Experiment 007: our own agent engine vs LangGraph

**Date:** 2026-12-17 · **Where:** Windows work laptop (CPU) · **Versions:** langgraph 1.2.18, langgraph-checkpoint-postgres 3.3.0, Postgres 17 (Docker, same laptop), qwen2.5:3b Q4 via Ollama.

## Question

We built an agent as a state machine. What would LangGraph have given us for free, and what must we write in both cases?

## Method

The **same steps** (prompts, search, checks) run on both engines. Only the part that walks the steps is different. Every row below was run, not read in a manual. "LangGraph alone" means without the rules we added.

```text
                 ┌─ state_machine/engine.py + postgres_store.py   (ours)
handlers.py ─────┤
                 └─ lg_agent/graph.py + saving.py                 (LangGraph)
```

## Results: behaviour

| Test | Ours | LangGraph alone |
|---|---|---|
| Same request, fake LLM (4 cases) | Same path, reasons and notebook | Same |
| Same vague request + reply, real qwen | Same report | Same |
| Forbidden move (CLASSIFY → DONE) | Refused | **Followed** |
| Jump to a step that doesn't exist | Impossible (moves are an enum) | **The run ends with no error, as if finished** |
| Tool without permission | Our handler refuses; run is FAILED, reason saved | Our handler refuses; the error goes up to the caller |
| Endless loop | Stops after 3 visits | Stops after 10,007 steps (default); VERIFY ran 5,002 times |
| A step fails once | Retried | Not retried. The default `RetryPolicy` also skips `RuntimeError` |
| A step is too slow | Stops waiting (the thread runs on) | Only for `async` steps; refuses normal functions |
| Crash in SYNTHESIZE, then resume | Only SYNTHESIZE runs again | Same |
| Saved history | Last notebook + list of steps, readable `jsonb` | **Every version** of the notebook, in a binary format |
| Same run continued twice at once | First one wins, second gets an error | **Last one wins, no error** |
| Ask and wait | `--reply`, back to CLASSIFY | `interrupt()`; the step runs again from its first line |
| Reply to a finished run | Error | Ignored, no error |

## Results: time of the engine itself

Five fake steps, no LLM, saved after every step. Median of one run; the two values are from two executions of `lg_agent.overhead_demo`.

| | Ours | LangGraph |
|---|---|---|
| Memory only (n=200) | 2.5 / 3.2 ms | 5.1 / 6.9 ms |
| Saved in Postgres (n=30) | **379 / 466 ms** | 112 / 92 ms |

Ours is slower with Postgres because it opens a **new connection for every save**; LangGraph keeps one open. A connection pool should fix most of it (not tested). A real run takes about 20 to 100 s on this laptop because of qwen, so neither engine matters for the total today.

## What LangGraph gave us

- The loop that walks the steps
- Saving after every step, and resume
- All old versions of the state ("time travel")
- `interrupt()` for waiting
- A drawing of the graph

## What we had to write in both cases

- Every step, prompt and check
- Which moves are allowed, and the visit limit
- Which errors to retry
- Which tools each task may use
- Protection against continuing a run twice, and against late replies (for LangGraph, the first one is still missing)

## Decision (proposed, the owner decides)

Keep **our engine** as the main one. The flow is small and fixed, its rules are strict by default, and the saved runs are easy to read. LangGraph stays as a tested alternative in `lg_agent/`.

**Change to LangGraph when** we need steps that run at the same time, many agents or sub-graphs, streaming to a chat interface, or time travel.

## Three trade-offs

| Choice | We gain | We give up |
|---|---|---|
| Our engine | Strict rules, few dependencies, full understanding | We maintain it, and must build new features ourselves |
| LangGraph | Saving, waiting and history ready-made | Loose defaults, many packages (one needed a security check), its own storage format |
| Same handlers for both | A fair test; changing engine is cheap | We didn't use LangGraph-only features, such as parallel steps |

## Limits of this test

One laptop, one small flow, synthetic documents. Parallel steps, sub-graphs, async steps, streaming tokens and many users were not tested.

## Run it

```
cd agent-runtime
..\rag-engine\.venv-lc\Scripts\python -m pytest -q tests/test_lg_agent.py tests/test_lg_saving.py tests/test_lg_reply.py
..\rag-engine\.venv-lc\Scripts\python -m lg_agent.limits_demo
..\rag-engine\.venv-lc\Scripts\python -m lg_agent.overhead_demo
```

Expected: 15 tests pass; the demos print the tables above (times will differ). Needs `docker start localmind-pg`. If Postgres is down, the saving tests are skipped and the overhead demo stops with a connection error.
