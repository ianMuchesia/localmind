# LOCALMIND: handoff to a new AI coding assistant

Written 21 Dec 2026, at commit `0b9bd54`. Until now the project was built with Claude Code. This file has what a new assistant needs to continue.

## 1. Read in this order

1. This file.
2. [PLAN.md](PLAN.md): the full plan, phases 1 to 8. Never drop anything from it.
3. [PROGRESS.md](PROGRESS.md): what is done, with measured numbers. The newest Phase 5 lines and "Next step" are current. The "Current position" header at the top is old (it still says Phase 1).
4. [CLAUDE.md](CLAUDE.md): the engineering rules. They apply to **any** assistant, not only Claude.

## 2. What the project is

A self-hosted AI platform with open models only. It is the owner's personal project and preparation for a technical interview, so the owner must be able to run and explain every part.

**Hard rules**

- The **application** never calls a hosted model API (OpenAI, Anthropic, Gemini and others). All inference and embeddings run locally. Using a hosted assistant to write the code is separate from this rule.
- No managed vector database or managed inference service.
- Synthetic documents only. No secrets in git.
- Never invent test results or benchmark numbers. Say what was measured and what is only expected.
- Do not start a new phase without the owner's yes.

## 3. How the owner wants to work

- **Build a whole block, test it, then discuss it in parts, file by file.** Do not stop after every small piece.
- **Very simple English.** Short sentences, full concrete examples, small tables. Answer the question that was asked, and do not rush to the next topic.
- Add a short "For your book" note after each idea. The owner writes these by hand.
- Do not hide gaps or mistakes. Say what does not work.
- Decide with data, not guesses. No hardcoded word lists. Do not use the small model as a judge.
- Do not repeat warnings about company data. This is not company work.
- At the end of a block: update PROGRESS.md, commit, push.

**Decisions already made by the owner (do not reopen)**

| Topic | Decision |
|---|---|
| Main engine | Our own state machine. LangGraph stays as a comparison |
| Hermes | Not used. Reasons in [hermes-notes.md](docs/interview-notes/hermes-notes.md) |
| Saving runs | Postgres, not files. No Temporal |
| Web search | Keep all websites, show numbered sources, no allow list |
| Which pages to open | Always the first 2 that work |
| `user_id` and permissions | Later |

## 4. Where we are

| Phase | Status |
|---|---|
| 1 Local inference, 2 Quantization and GPU | Done |
| 3 RAG engine | Done; a few owed items are listed in PROGRESS.md |
| 4 Agent state machine | Done, compared with LangGraph and Hermes |
| 5 Web search | 5.1 to 5.4 done. **5.5 is written and tested, but not yet discussed with the owner.** 5.6 not started |
| 6 LiteLLM and LibreChat, 7 Kubernetes, 8 Observability and security | Not started |

**The web search path**

```
search_adapter/search.py   ask SearXNG, take the first 5 results
web.py                     open 2 pages
extraction/                download with limits, block private addresses, clean the HTML
best_parts.py              cut, embed, score, keep the best parts
web_tool.py                give text to the agent and links to the user
agent-runtime/state_machine/handlers.py   SEARCH step, warnings added by code
```

**Next steps**

1. Continue the 5.4 discussion. File 1, `best_parts.py`, is done. Next are `extraction/text.py`, `evaluation/measure_scores.py` and `evaluation/attack_model.py`.
2. Owner decides how much web text the model gets (`ROOM` in `best_parts.py`, now 5,000 characters). Measured on 8 questions, with code neighbours: 5,000 keeps 69 of 83 nearby commands, 7,000 keeps 83 of 83. The longest text was 1,306 and 1,752 tokens, in a 4,096-token window.
3. Discuss 5.5 in parts.
4. 5.6: run a set of questions through the full path, then write the Phase 5 notes in `docs/`.

## 5. Known weak points

Check these yourself. Do not take them, or the earlier results, on trust.

- **Close but wrong documents.** "RabbitMQ does not start after a reboot" matched an old memory incident (cosine 0.730). The model told it as today's problem, and the web was never asked. This is the most important open problem in 5.5.
- **The small model obeys text in web pages.** With qwen2.5:3b it obeyed 2 of 4 visible attacks, one run each. The prompt rule against it is not protection.
- **The 0.72 minimum score has a very thin margin.** On new questions the lowest good score was 0.722 and the highest nonsense score was 0.718.
- **Invented product names pass** when the topic is real (4 of 6). An idea, not built: say when a word from the question appears on no page.
- **The neighbours measurement favours the fix**, because it counts commands next to the best pieces. It does not prove better answers. The helm question got worse at 5,000 characters (9 to 6 of 13).
- **Citations can be useless.** In the nginx run, every line cited all 4 websites.
- **The "only one site says this command" warning** has been tested with fake data only.
- The cleaner does not catch every hidden text, for example white text on white. It does not read PDFs or pages that need JavaScript.
- The download limit of 10 seconds is per wait, not for the whole page.
- Similar scores in [Experiment 008](docs/experiments/008-three-engines-60-new-requests.md) (44 and 45 of 60) are not a real difference.

## 6. Run it

**What runs where**

| Service | Address | Notes |
|---|---|---|
| Ollama | 127.0.0.1:11434 | models `qwen2.5:3b` and `nomic-embed-text` |
| SearXNG, container `localmind-searxng` | 127.0.0.1:8890 | needs `search-engine/searxng/.env` |
| Postgres, container `localmind-pg` | 127.0.0.1:5440 | pgvector, database for saved runs |

On the Windows laptop, ports 8080, 5432, 5433 and 5434 belong to other programs. Do not stop them.

**Not in git, so each machine needs its own**

- `search-engine/searxng/.env` with one line: `SEARXNG_SECRET=` and a long random text.
- `rag-engine/data/`: the document pieces and embeddings. See [rag-engine/README.md](rag-engine/README.md).
- The Python environment `inference-lab/benchmarks/.venv`, with `rag-engine/requirements.txt` installed.
- The Postgres container. The connection string is in `rag-engine/rag/pg_store.py`.

**Start (Windows cmd, from the repo folder)**

```
docker start localmind-pg
cd search-engine\searxng
docker compose up -d
```

**Test**

```
cd search-engine
..\inference-lab\benchmarks\.venv\Scripts\python -X utf8 -m pytest -q
cd ..\agent-runtime
..\inference-lab\benchmarks\.venv\Scripts\python -X utf8 -m pytest -q
```

Last result on the Windows laptop, 19 Dec: search-engine 50 passed; agent-runtime 98 passed, 3 skipped. More agent tests are skipped when Postgres is off.

**Try the full path**

```
cd agent-runtime
..\inference-lab\benchmarks\.venv\Scripts\python -X utf8 -m state_machine.cli "Investigate: our nginx server returns 502 Bad Gateway to all users since 10 this morning"
```

This took 172 seconds on the laptop CPU. Add `--no-web` to use only our own documents.

On Linux, use `../inference-lab/benchmarks/.venv/bin/python` in place of the Windows path.
