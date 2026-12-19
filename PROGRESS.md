# LOCALMIND — Progress Tracker

> **Resume protocol:** new chat, any machine → `git pull` → tell Claude "continue". Claude reads this file + PLAN.md + CLAUDE.md and picks up at **Next step**.
> Claude updates this file at the end of every block.

**Interview:** technical process starts **7 Dec 2026**. Schedule in [PLAN.md §9](PLAN.md#9-execution-schedule).

---

## Current position

- **Phase:** 1 — Local inference laboratory
- **Milestone:** 001 — Local Inference Infrastructure
- **Repo:** https://github.com/ianMuchesia/localmind (public)
- **Block:** Phase 2 — 2.1–2.6 ✅ — **Phase 2 complete** (GPU platform = **Kaggle T4 x2**; Colab free GPU unreliable)
- **2026-12-02 (Windows/work):** block 2.3 ✅ ([Exp 003](docs/experiments/003-partial-gpu-offload-ngl.md)), block 2.4 ✅ ([Exp 004](docs/experiments/004-batching-t4.md)). 57 tests pass on Windows (user ran them). Kaggle session ENDED → llama.cpp build gone (rebuild = Cell D, ~38 min, only if needed).
- **2026-12-02 (Windows/work, later):** block 2.5 ✅ [Exp 005](docs/experiments/005-gptq-awq-fp16-vllm-t4.md) — vLLM 0.34.0 on T4: GPTQ 87.7 / AWQ 80.4 decode (tie once clocks counted: 1170 vs 1020 MHz), FP16 9.3 = THROTTLED (315 MHz, power cap), 4-bit → 69.5 vs 42 users, vLLM 32 users = 1096 tok/s (2.4× llama.cpp). My Marlin prediction was WRONG (vLLM log: MarlinLinearKernel on T4). 65 tests pass (user ran).
- **2026-12-02 (Windows/work, evening):** block 2.6 ✅ [Exp 006](docs/experiments/006-tensor-parallelism-2x-t4.md) — TP=2 on 2×T4 (PHB/PCIe): decode 89.7 → 135.6 (1.51×, part clock: 1230 vs 1335/1440 MHz), 32 users 1126 → 1485 (1.32×), KV capacity 70 → 148 users. Lesson: fits on 1 GPU + throughput → copies (data parallelism); TP for latency / too-big models. **Phase 2 DONE.**
- **Phase 3 (RAG) started 2026-12-02.** Theory done with user: what RAG is, embeddings, chunking (recursive + overlap; overlap is an add-on, not a method). Block plan 3.1–3.10 (docs → ingestion/chunking → embeddings → Chroma → FAISS → gold eval → reranking → failure cases → generation → LangChain/LlamaIndex).
- **Decision:** corpus = fictional "Kiboko Pay" wallet app, DEVELOPER-style topics (callbacks, login/OTP, deploys, queues, DB jobs), NO finance/tax jargon (user hated a tax RAG). Claude writes docs by hand (option A) with planted traps; world + traps in [synthetic-enterprise-data/README.md](synthetic-enterprise-data/README.md) (README is NOT indexed).
- **Block 3.1 ✅ (2026-12-02):** 100 docs, ~17k words: ARCH 8, DB 10, API 15, RUN 20, INC 25, SUP 15, POL 7. Traps planted (see synthetic-enterprise-data/README.md). User said docs felt short → runbooks/incidents written longer (multi-chunk). Generator scripts were one-off (scratchpad); the .md files are the source of truth.
- **Block 3.2 ✅ (2026-12-03, Windows):** user REBUILT ingestion.py, chunking.py, chunk_stats.py by pasting piece by piece after Claude explained each (new rule: show code in chat in small pieces; user pastes into files — see memory). 18 tests pass (user ran). Corpus → fixed 125 chunks (median 123 words) vs recursive 196 (median 74). Bug found via output: duplicate '# Title' line (fixed in clean()).
- **Known weakness (decision: measure first, option C):** merge_small glues a tiny section into the NEXT one and the chunk takes the next heading → misleading section labels (e.g. RUN-008 'Step 3' labelled 'Do not'). Text is intact. Re-check in block 3.6; fix options A (label both headings) or B (min_words 20).
- **Block 3.3 ✅ (2026-12-03, Windows):** user pasted embeddings.py (Ollama /api/embed, nomic prefixes, batches of 32, L2-normalised float32), embed_corpus.py (saves data/emb-<strategy>.npy + .json with chunk_ids guard), search.py (brute-force numpy `vectors @ q`, argpartition top-k). 29 tests pass (user ran). Measured on work-laptop CPU: recursive 196 chunks in 64.1 s (3.1/s), fixed 125 in 71.7 s (1.7/s) → cost follows tokens, not chunk count; 768 dims, 588 / 375 KiB. Query embed ~80 ms (889 ms cold) vs search ~0.25 ms → search is NOT the bottleneck at this size.
- **Baseline failures seen (3 manual queries, NOT yet a measured rate):** (1) "what does KP-4021 mean?" → no KP-4021 chunk in top 5, #1 = KP-4012 runbook (embeddings blur look-alike codes → hybrid/BM25 later); (2) "rate limit per minute?" → SUPERSEDED API-012 (100/min) ranked #1 above current API-011 (300/min), both strategies (→ status filter in Chroma `where`); (3) merge-label weakness visible (INC-001#0 text "Summary:" labelled 'Impact'). **Decision (user agreed): don't fix yet — keep as baseline, measure in 3.6, then fix and re-measure.**
- **Block 3.4 (2026-12-03):** chroma_store.py written (build/search/compare, --raw, telemetry off, embedding_function=None) + 4 tests (skip if chromadb missing) — **NOT RUN**: chromadb 1.5.9 download crawled at 20 kB/s on work network (other downloads fine). **Decision (user): pgvector first** (user already has Docker; most common in industry); Chroma install + run later (e.g. at home). Theory covered: Chroma storage (SQLite + HNSW), cosine distance, L2 vs cosine, FAISS index types (Flat/IVF/HNSW/PQ), k-means, recall@k, pgvector. Notes: [docs/interview-notes/phase3-rag-notes.md](docs/interview-notes/phase3-rag-notes.md).
- **pgvector ✅ (2026-12-03, Windows, user ran):** container `localmind-pg` (pgvector 0.8.7, pg17) on **127.0.0.1:5440** (5432/5433/5434 taken by other projects — don't touch them). pg_store.py (user pasted): build/search/compare/--explain/--force-index/--probes. 34 passed + 1 skipped (chroma). Build 196 rows 0.16 s, 1016 kB (ivfflat: 1904 kB). **Measured recall@5 vs brute force (5 questions):** no index 1.00; ivfflat lists=14 probes=1 **0.64** (KP-4021 question 0.0 = wrong section); probes=14 1.00. `--current-only` removed superseded API-012 → 300/min doc #1. EXPLAIN: B-tree on status → 193 rows → top-N heapsort (exact, no vector index).
- **pgvector HNSW (default ef_search 40):** recall@5 1.00 vs brute (5 questions).
- **Block 3.6 ✅ (2026-12-03, user ran):** gold set `synthetic-enterprise-data/evaluation-dataset/gold.jsonl` — 40 questions, doc-level relevance (works for any chunking), categories direct 21 / lookalike 5 / code 3 / similar-incident 2 / outdated 4 / contradiction 1 / missing 2 / secret 2, `avoid` = superseded/contradicting docs. evaluate.py (user pasted) + 7 tests (41 pass, 1 skip). **Measured (brute, k=5):** recursive hit 0.97 MRR 0.86 P@5 0.51; fixed hit 0.97 MRR 0.86 **P@5 0.34**; `--current-only` outdated MRR 0.62→0.88, avoid-doc in top5 4/4→1/4. Only miss: q35 contradiction (SUP-007 FAQ is labelled *current*, beats POL-002 which is not in top 5). Lookalike 1.00 is flattered by API-010 (lists all codes). No-answer top scores 0.66/0.73 vs answerable median 0.78 → score threshold can't detect "no answer". Latency: embed p50 ~60–76 ms, search ~0.1 ms. Results in rag-engine/results/.
- **Block 3.7 ✅ (2026-12-03, user ran):** rerank.py (user pasted; `Reranker` Protocol + `rerank()`), evaluate.py `--rerank minilm|mmarco --candidates 20`, test_rerank.py (3 tests — user to re-run pytest after the rename reranker.py→rerank.py). Ran with the **kenya-tax-assistant venv** (has torch 2.15 + sentence-transformers 6.2, models cached; `HF_HUB_OFFLINE=1`) — no new installs. **Measured (recursive, current-only, top 20 → 5):** baseline hit 0.97 / MRR 0.89; MiniLM-L6 0.97 / 0.89 (code MRR 1.00→0.67, broke q27 KP-2003 — same "no gain" as the tax project), 1.3 s/q; **mmarco-mMiniLMv2-L12 1.00 / 0.95** (lookalike MRR 1.00, q21 now has API-009 at #4 but RUN-006(4012) still #2), **2.7 s/q** CPU. q35: POL-002 enters top 5 (#2 minilm, #5 mmarco) but SUP-007 FAQ still #1 → reranker = relevance, not truth. **No-answer separation:** mmarco top scores −4.64 / −0.01 vs answerable median 5.23 (search scores were 0.66/0.73 vs 0.77) → threshold looks possible, only 2 no-answer questions. bge-reranker-v2-m3 GGUF (llama.cpp `--reranking`, port 8092) not downloaded yet (path mistake) — optional.
- **Block 3.8a ✅ hybrid search (2026-12-08, Windows, user ran):** bm25.py + hybrid.py (user pasted; RRF k=60), evaluate.py `--retrieval vector|bm25|hybrid` (brute backend), test_bm25_hybrid.py → **47 passed, 5 skipped** (tests run with `..\inference-lab\benchmarks\.venv`; evals with the kenya-tax-assistant venv). **Measured (recursive, current-only, k=5):** vector 0.97/0.89 (lookalike 0.90); BM25 0.97/0.79; hybrid **0.95/0.86, lookalike 0.74 (worse)**; after adding NLTK stop words: BM25 0.97/0.79 (lookalike 0.85), hybrid **0.97/0.89, lookalike 0.87** (= tie with vector); hybrid+mmarco (before stop words) 1.00/0.95 = same as vector+mmarco. Cause found: "4021" in 12 chunks (warnings mention look-alikes), filler words scored ("mean" IDF 4.35 > "4021" 2.74). q10 miss = synonyms (shop/merchant). RRF score flat 0.033 → no use for no-answer. Notes §9b.
- **Block 3.8b ✅ contradiction (2026-12-08, user ran evals):** tried an authority/age ranking rule — **dropped** (user's point: an old doc can still be valid; guesses hide correct answers; only SUP-007 was >1 year old = fitting the test). Instead: ingestion reads optional header `supersedes: ID[, ID]` and marks those docs superseded (unknown id = IngestError); POL-002 now has `supersedes: SUP-007`. 49 passed, 5 skipped. **Measured (current-only):** avoid-doc in top 5 **0/4**; vector 0.97/0.89 but q35 still a miss (POL-002 ~#9); **hybrid 0.97/0.90, q35 hit (POL-002 #2, "by hand" exact words)**. ⚠️ At home after `git pull`: `python -m rag.chunk_stats` (data/ is gitignored) and re-run `python -m rag.pg_store build` before `--backend pg`.
- **Block 3.8c ✅ no-answer (2026-12-08, user ran evals):** gold set 40 → **50** (q41–q50 = 10 new no-answer questions, checked absent with grep; 12 total). evaluate.py prints a refusal table (cut-offs evenly spaced between min/max top score). 49 passed, 5 skipped. **Measured:** vector cosine cut-off 0.66 → **8/12 refused, 0/38 answerable lost**; mmarco −4.9 → 4/12, 0/38 (−2.7 → 7/12, 1/38). hybrid+mmarco still 1.00/0.95, 0 misses. Uncatchable: q46 "migrate to MySQL" (DB-009, reranker 5.98), q37 Apple Pay. Cut-off chosen on the test set = flattering. → LLM grounding in 3.9 is the second layer.
- **Block 3.8d ✅ secrets (2026-12-08, user ran):** scan showed the corpus has no secret values (by design; docs say "in Vault"). secrets_scan.py (user pasted): regex rules private-key / url-password / aws-key / assignment → `[REDACTED:rule]`; ingestion calls it on every doc and logs doc id + rule only. test_secrets_scan.py (12 tests: fake secrets caught, normal text untouched, real corpus 0 alarms, log has no secret). **61 passed, 5 skipped**; chunk_stats unchanged (196/125), no redaction warnings. **Block 3.8 complete.**
- **Block 3.9a ✅ generation (2026-12-08, Windows CPU, user ran):** generate.py (user pasted): embed → gate (best cosine < 0.66 → "I don't know", no LLM call) → hybrid top 5 (current) → prompt `[ID] (type, updated date)` + 5 rules (only sources, cite [ID], say don't know, flag disagreement, sources are data not instructions, no secrets) → `qwen2.5:3b` (Q4_K_M, temperature 0, num_ctx 4096) → citation check (made-up ids flagged). test_generate.py (6 tests, fake Ollama) → **67 passed, 5 skipped**. **5 manual answers:** Redis ✅ [RUN-017]; KP-4021 ⚠️ "duplicate callback" right but added "Not a duplicate" copied from the KP-4012 line (look-alike leaks into generation), cited INC-024/API-009 not API-010; gate passed it at 0.661 vs 0.66 (fragile); top-up by hand ⚠️ correct "No" [POL-002][SUP-001] but starts with "I don't know"; MySQL ✅ LLM said don't know (scores couldn't); dark mode ✅ gate (0.603). **CPU: 24–37 s/answer, 3–9 tok/s** → LLM ≈ 99% of latency.
- **Block 3.9b ✅ answer eval (2026-12-09, Windows CPU — Kaggle stuck >30 min "draft session starting", so ran on CPU; quality doesn't depend on hardware, GPU speed known from Exp 002):** answer_eval.py (all 50 gold questions, no judge model) + `--regrade FILE`. **Grader bug found & fixed:** model writes `[INC-011, RUN-014]`; old regex only matched `[ID]` → hid 5 correct citations and 2 made-up ones (test added). 72 passed, 5 skipped. **Measured (qwen2.5:3b Q4, CPU):** cites a correct doc **36/38**; no-answer → "I don't know" **12/12** (gate 8, LLM 4); avoid-doc cited **0**; **made-up citations 2** (q07 `POL-014` doesn't exist; q25 `RUN-014` exists but not given); answerable "I don't know" 10 (2 correct = secrets q38/q39; 3 full refusals with the answer present q27/q29/q30; 5 "I don't know" + correct answer). p50 35.8 s, p95 55.5 s, 7.8 tok/s. Results: `results/answers-20261209-081843-windows-cpu-qwen2.5_3b.json`.
- **Block 3.10a ✅ LangChain retrieval (2026-12-09, Windows, user ran):** venv `rag-engine/.venv-lc` (fresh; `requirements-lc.txt`: langchain-core 1.7.1, langchain-ollama 1.2.0, langgraph 1.2.18, numpy 2.5.5, pytest 8.4.2). `lc_pipeline/retrieval.py` (user pasted; folder not named `langchain` to avoid shadowing): our chunks → `Document` → `OllamaEmbeddings` → `InMemoryVectorStore` (source read: brute-force cosine + argsort, = our search.py) with status filter; scored with our gold set. **Measured (current-only, k=5):** LangChain default **no nomic prefixes → lookalike MRR 0.62** (ours 0.90), overall 0.89 (average hid it); with `--prefix` first run 1.00/0.91 + q35 hit — **bug**: LangChain `embed_query` calls `self.embed_documents` → my override added both prefixes (query vector cosine 0.961 vs ours); fixed (call `OllamaEmbeddings.embed_documents` by name) → query cosine 1.0 → **0.97/0.89, lookalike 0.90, q35 miss = identical to our code**. Index 196 chunks ~51–65 s (no persistence in InMemoryVectorStore).
- **Block 3.10b ✅ LangChain chain (2026-12-09, user ran):** `lc_pipeline/chain.py` (user pasted): `{"context": retriever | format_docs, "question": RunnablePassthrough()} | ChatPromptTemplate(our SYSTEM) | ChatOllama(qwen2.5:3b, T=0, num_ctx 4096) | StrOutputParser()`; store cached with `InMemoryVectorStore.dump/load` (`data/lc-store-recursive.json`, build 65 s → reload 1 s). **3 questions (CPU):** Redis ✅ [RUN-017] 26.5 s; dark mode ✅ "I don't know" but **18.2 s LLM** (no gate in LangChain; ours 0 s); MySQL ✅ "I don't know" 20.0 s. Same prompt + model = same quality; missing out of the box: gate, citation check, secret scan. **Phase 3 complete** (owed: FAISS short, Chroma run).
- **Block 4.1 ✅ state machine rules (2026-12-09, user pasted states.py):** `agent-runtime/state_machine/` (renamed from `state-machine/` so it can be imported; `pytest.ini` pythonpath=.). `State` enum (RECEIVED, CLASSIFY, PLAN, RETRIEVE, SEARCH, VERIFY, SYNTHESIZE, DONE, FAILED), `ALLOWED` moves, `MAX_VISITS = 3` loop limit, `Run.move()` = gatekeeper (FAILED allowed from anywhere, DONE/FAILED final), every move goes into `trace` with a reason + UTC time. 7 tests pass.
- **Block 4.2 ✅ engine (2026-12-09, user pasted engine.py, user ran):** `engine.py`: loop = find the handler for the state → call it in a thread with a time limit (`TIMEOUT_S = 120`) → retry once (`RETRIES = 1`) on crash/timeout → else FAILED with the reason → check the suggested move with `Run.move()` (refused → FAILED). Handler only SUGGESTS (next state, why); the rules decide. `Run.data` dict added for step results. Known limit: Python can't kill a thread — on timeout the engine stops waiting but the thread runs on (real kill = separate process). `tests/test_engine.py` (7 tests, fake handlers, no LLM) → **14 passed in 0.28 s**.
- **Block 4.3a ✅ handlers (2026-12-09, user pasted handlers.py, user ran):** `handlers.py`: `Tools` toolbox passed in (llm, retrieve, search=None until Phase 5) so tests use fakes. CLASSIFY = LLM one word (question/investigation; odd reply → question). PLAN = permission table `TOOLS_FOR` (question: retrieve; investigation: retrieve+search; search dropped while not built). RETRIEVE = RAG top 5 + best cosine. VERIFY = no LLM: best cosine ≥ 0.66 (Phase 3 gate) → keep docs; no evidence + search allowed + not searched → SEARCH; else SYNTHESIZE with nothing. SEARCH checks permission itself (2nd lock). SYNTHESIZE: no evidence → I don't know without LLM; else Phase 3 SYSTEM rules (+ REPORT headings for investigation) + citation check. `make_handlers` wraps worker(run, tools) → worker(run) (`f=f` lambda trap). Reuses `rag.generate` (pytest.ini pythonpath += ../rag-engine). `tests/test_handlers.py` 8 tests → **22 passed in 0.33 s**.
- **Block 4.3b ✅ first real run (2026-12-09, Windows CPU, qwen2.5:3b, user pasted cli.py + ran):** `cli.py` = real tools (Ollama chat + rag-engine hybrid top 5, current only). **Measured:** payment report → investigation, cosine 0.693, report in 43.2 s but **cites []** and describes the read-replica lag incident (wrong incident for a vague request) — engine still said DONE; Redis → question, 0.820, 25.4 s, cites RUN-017 + INC-002 ✅; dark mode → 0.571 < 0.66 → I don't know in **0.7 s** (only classify) ✅. Bug fixed: trace time was rounded to seconds → milliseconds.
- **Block 4.4.1 + 4.4.2 ✅ (2026-12-09, 26 tests pass):** `grounded` = said I don't know, or ≥1 citation and none made up; otherwise trace says "NOT GROUNDED, do not trust" + cli prints a WARNING. RETRIEVE trace lists doc ids (best first, no repeats). **Measured re-run (user ran):** payment report → RETRIEVE shows SUP-006, INC-010 (replica-lag incident), RUN-019 (incident report template) = why the report described the wrong incident; cites [] → NOT GROUNDED + WARNING ✅; answer word-for-word same as before (temperature 0); 50.5 s CPU. Hypothesis (not measured): in report mode (headings) qwen2.5:3b drops citations (0 both runs) while plain answers cite well → test with more reports in 4.6.
- **Block 4.4.3 ✅ ask-back (2026-12-16):** new terminal state NEEDS_INPUT (CLASSIFY → NEEDS_INPUT), CLASSIFY may answer `vague`, fixed ASK_BACK text (no LLM), 27 tests. Real check on 4 requests: model never says vague (0/2). Read groundtruth-ke POSTMORTEM → lessons: build the exam first, one change at a time, code does format/checks, small model does less, JSON schema for sources, log prompt length, check Qwen2.5-3B licence.
- **Block 4.6a ✅ agent exam + baseline (2026-12-16, Windows CPU, qwen2.5:3b, user ran ~25 min):** `evaluation/requests.jsonl` 31 labelled requests (a 11 questions, b 9 investigations, c 7 vague, d 4 not in docs; user agreed labels; never use them as prompt examples = leakage). `evaluation/agent_eval.py` grades with rules (answer = DONE + not I-don't-know + grounded + cites a correct doc; ask_back = NEEDS_INPUT; dont_know). `--classify-only` (fast), `--only`, `--regrade`. Kaggle cells `agent-runtime/kaggle-cells-4.6.md`. **Baseline 17/31:** questions 9/11 (a02 made-up SUP-015 citation, a09 needless I don't know), investigations **4/9** (5 reports cite nothing), vague **0/7** (all classified investigation; c02/c07 saved by gate → still fail), not in docs 4/4 (d02 LLM said I don't know). Task right 24/31. Median 35.9 s question, 57.5 s report. File `results/agent-20261216-153608-baseline-qwen2.5_3b.json`.
- **Block 4.6b vague detection (2026-12-16, --classify-only, CPU):** try 1 = 2nd yes/no LLM question → said "no" to ALL 16 (investigations 0/9, vague 7/7 — no skill, just a lean). Try 2 = code: `state_machine/catalogue.py` (systems from ARCH-001 + aliases + error codes KP-xxxx / HTTP nnn); LLM keeps question-vs-investigation (24/24 always), code decides specific-vs-vague → **31/31 on the exam, but FLATTERING (leakage):** I wrote both exam and aliases (replica, database, sweeper, OTP, queue match exam wording). Known misses: features not in catalogue ("top-ups failing" without a code), false specific ("queue or database, I don't know"). `--exam FILE` option added.
- **Block 4.6c–e vague detection, measured (2026-12-16, --classify-only, CPU):** fresh exam = 30 requests drafted by ChatGPT from a prompt (invented names: TillBridge, MobiLink...; user accepted labels; c08/c10 renamed b13/b14; known label contradiction b10 vs c07). **Extract-then-decide:** qwen copies system/error/symptom/scope into forced JSON (Ollama `format` schema), code drops values not copied from the request (word check: ≥70% of words), rule = error OR symptom with (system OR scope). Results: catalogue on fresh **14/30** (investigations 1/14 — word list does not generalise); extract with exact-substring check 19/30 (shortened phrases thrown away); **word check + stricter rule: fresh 24/30, old 29/31 = CURRENT**. Tried JSON-only (no one-word step, 'nothing wrong → question'): fresh 22/30, old 23/31 — questions broke because qwen puts the question's topic in `symptom` → reverted. Remaining misses: 3 short complaints → question ("cashout not working"), generic system kept ("Kiboko Pay", "the app", "the system"), wrong box (HTTP 502 as symptom). Fresh set is now SEEN.
- **Block 4.6f–h end-to-end (2026-12-16):** hint fix (every I-don't-know gets a code-written ask-back hint; traced: vague "cashout not working" → question → gate 0.663 passed → LLM refused safely). Exam runner stops after 3 FAILED in a row (Ollama died on Kaggle 1st try); Kaggle Cell A needs `apt-get update` (zstd 404); Cell D0 health check. **E2E exam** `evaluation/requests_e2e.jsonl` (50; written by an independent agent from the docs only). **Kaggle T4, measured:** grader **26/50**, task right 45/50, median **1.9 s**/request (CPU ~36 s). Claude review (judgment, `results/review-20261216-e2e-kaggle-t4.md`): questions 7 right + 4 right-but-start-with-I-don't-know + 1 wrong citation + 2 missed; reports 10/15 uncited and often retell the old incident as current; vague 0 dangerous (6 ask back, 4 I-don't-know + hint); not-in-docs: d09 invented a procedure (caught: made-up citation → NOT GROUNDED), d08 false claim inside a refusal (not caught).
- **Block 4.7a (2026-12-16, 56 tests):** reports as forced JSON: `report_schema(given)` built per request — every part (summary, likely_cause, next_steps[]) MUST have `sources`, and sources may only be the given ids (`enum`); code checks ids, drops parts that say I don't know (laptop: summary said IDK but cause + 4 steps were cited → first version threw all away, fixed), writes the report text itself. Laptop check: Ollama enforces enum, but the model then SWAPS to an allowed id (RUN-007 → SUP-011 / RUN-006) — wrong fact that passes all checks. Also seen: report retells the old incident ("started at 10:00" from INC-001); SYSTEM rules + REPORT_JSON contradict each other (brackets vs ids only in sources, 5 sentences vs ignore limit); CLASSIFY prompt still offers dead word `vague`. Kaggle `--only b` run 2026-12-16 15:00 gave IDENTICAL results to the old run (4/15, same citations) → almost certainly OLD code (Cell C not re-run) — NOT a measurement of 4.7a.
- **4.7a measured on Kaggle T4 (2026-12-17, commit 5fb4d8b): investigations 15/15** (was 4/15), 0 NOT GROUNDED, median 6.3 s. Seen exam, and the grader does not check if the text is true. [Review](agent-runtime/evaluation/results/review-20261217-e2e-b-json-reports.md): 7 reports tell an old incident's numbers/facts as today's; b08 leaked prompt text; b12 gives the opposite command because the "Switching off" chunk of RUN-014 was never retrieved.
- **Traces (2026-12-17):** every eval run now also writes `agent-…-traces.md` with each request's full prompts, sources, raw replies and path, so a failure is read from the file and never re-run. (The 2026-12-17 Kaggle file has no prompts; the same b07 request on the laptop gave a different report, without the DNS mix: one run is not proof.)
- **4.7b written (2026-12-17, 61 agent + 74 rag tests pass):** (1) `rag/parent.py`: investigations get the WHOLE runbook, not only the found piece; (2) `REPORT_PROMPT`: own clean prompt (incidents are OLD, today's facts only from the request, no bracket rule, no leaked wording). One laptop run of b12 now gives `maintenance off` (was `on`). Not yet measured on all 15.
- **4.7b on Kaggle T4 (commit 239f728): 15/15 again, median 5.9 s.** [Review](agent-runtime/evaluation/results/review-20261217-e2e-b-fix2.md): b12, b08, b07 and b03 fixed; old facts told as today's 7 -> 4 reports; b09 worse (steps for KP-4012), b10 invents one command, b15 states an unproven cause. Known limits of a 3B model; not chasing 100%.
- **4.7c invented-command check (63 agent tests pass):** every text in backticks in a report must exist in what the model was given, else the report gets a WARNING line. On the 15 saved reports it flags only b10's invented command. Limits: misses commands without backticks, and wrong commands that are in the sources. The warning does not change `grounded` or the grade.
- **Report quality is CLOSED (user's decision, 2026-12-17): no more tuning on the 15.** Known limits are in the review files.
- **4.5a save + resume with FILES (67 agent tests pass):** `state_machine/store.py` (`FileStore`, one JSON per run in `agent-runtime/runs/`, not in git, safe swap on write), `Engine(store=...)` saves after every move, `Engine.resume(run_id)`, CLI `--resume RUN_ID`. Checked with a real killed process during SYNTHESIZE: resume ran only SYNTHESIZE. Known gaps: a FAILED run cannot be resumed; two processes could resume the same run.
- **Decisions (user, 2026-12-17):** files first to SEE the crash, then Postgres (`localmind-pg`, tables `agent_runs` + `agent_steps`); no Temporal.
- User crashed a run by hand and resumed it from the file (2026-12-17).
- **4.5b save + resume in POSTGRES (71 agent tests pass, 4 need `localmind-pg` and are skipped without it):** `state_machine/postgres_store.py`, tables `agent_runs` (now) + `agent_steps` (history), one transaction per save. `PRIMARY KEY (run_id, step)` = on a double click only the first save wins, and the engine then shows the winner's result. The engine's steps did not change. CLI default is Postgres, `--store file` without Docker. Checked by killing a real run.
- **Later (user's decision):** `user_id` on runs + owner check (IDOR) when there is a login; a connection pool (now one connection per save); deleting old runs.
- User crashed a run by hand and resumed it from Postgres; the command check caught 3 commands not in the sources on a request outside the 15.
- **4.5c human in the loop (76 agent tests pass):** `NEEDS_INPUT -> CLASSIFY` via `Engine.reply(run_id, text)`, CLI `--resume ID --reply "..."`. The reply is added under the first message, at most 2 replies (MAX_VISITS). Checked with real qwen: "payments are failing" -> asked -> "KP-4012 on callback-receiver since 10:05" -> same run DONE. **Phase 4.5 is complete.** Later: close runs that waited too long.
- Phase 4 notes written: [phase4-agent-notes.md](docs/interview-notes/phase4-agent-notes.md).
- **4.8 LangGraph, step 1 (2026-12-17):** `agent-runtime/lg_agent/` (graph.py, cli.py; runs with `rag-engine/.venv-lc`, langgraph 1.2.18). The SAME handlers as nodes, only the engine differs; LangSmith tracing forced off. 4 tests: same path, reasons and data as our Engine (question, off-topic, investigation, vague). Real question on the laptop: same 5 steps, nearly the same answer. Old empty folder `langgraph/` removed (name could hide the library).
- **4.8 step 2, limits (measured with `python -m lg_agent.limits_demo`, no LLM, langgraph 1.2.18; 7 LangGraph tests pass):** (1) forbidden move CLASSIFY -> DONE: LangGraph alone lets it pass (user guessed right). (2) endless loop: default recursion limit 10007, VERIFY ran 5,002 times in 3.7 s, then GraphRecursionError; ours stops after 3. (3) a failed step: no retry by default, and its default RetryPolicy skips RuntimeError (our LLMError). (4) timeout: only for async nodes; with a sync node it raises an error. So `graph.py` adds our own move check, visit limit and retry rule. Still missing in the LangGraph version: a step timeout.
- **4.8 step 3, save and crash (9 LangGraph tests pass; checked by killing a real run in SYNTHESIZE):** `lg_agent/saving.py` = LangGraph's PostgresSaver in schema `langgraph` (4 tables); CLI `--resume RUN_ID`. Resume ran only SYNTHESIZE, like ours. Differences measured: LangGraph keeps every version of the notebook (6 for one run; ours keeps only the last) but as binary msgpack, so a plain SELECT can't read it; two continues of the same run: LangGraph lets the LAST one win with no error, ours the FIRST. `durability="sync"` set on purpose (default saves in the background).
- **Security note (2026-12-17):** `orjson` has serious vulnerabilities with no official fix (Trail of Bits, 2026-12-10). The checkpointer 3.3.0 uses their patched fork `meteorjson`. `orjson` 3.13.0 is still in `.venv-lc` because langsmith + langgraph_sdk need it: OK for local experiments with our own data, NOT for a server that receives JSON from outside. Check again before Phase 6 (API).
- **4.8 step 4, ask and wait (13 LangGraph tests pass; checked with real qwen):** `interrupt()` in its own small node NEEDS_INPUT, CLI `--resume ID --reply "..."`, at most 2 replies like ours. Same request + reply gave the same path and the same report as our engine. Traps found: on resume the node runs AGAIN from its first line (an LLM call before interrupt() is paid twice), and a reply to a finished run is ignored with no error (the CLI checks).
- **4.8 step 5, comparison written: [Experiment 007](docs/experiments/007-own-engine-vs-langgraph.md)** + notes section 9. New tests: goto an unknown step ends the run silently on LangGraph. Engine cost (no LLM): memory ~3 ms ours vs ~6 ms; Postgres ~400 ms ours (new connection per save) vs ~100 ms. Proposed decision: our engine stays the main one, LangGraph is the tested alternative (user to confirm). **LangGraph part complete.**
- **Phase 4 done (18 Dec):** three-way comparison measured on Kaggle T4, 60 new requests, qwen3:4b-instruct: ours 44/60, LangGraph 45/60 (identical prompts in all 60; the 1-point gap = model noise, b08), Hermes 15/60 with 0 tool calls (model chooses not to search even when told to; tools were enabled). See docs/experiments/008-three-engines-60-new-requests.md.
- **Decision (19 Dec, user):** Hermes is not used in LOCALMIND; our engine stays the main one. Reasons: docs/interview-notes/hermes-notes.md section 8.
- **5.1 done (19 Dec):** SearXNG runs on the work laptop in Docker (`search-engine/searxng/`, 127.0.0.1:8890, pinned image, secret in .env). Checked: web page 200, JSON search 9 and 25 results from duckduckgo + google cse; google cse timed out once (normal).
- **5.2 done (19 Dec):** search adapter `search-engine/search_adapter/search.py`, 3 pieces typed and run by the user. User's decision: keep ALL sites and show numbered sources like AI chats (no allow list). Top 5 go to the model without links; code adds the links. SearchError = could not search, [] = found nothing. Web search returns something even for nonsense, so a relevance check is still needed (5.4/5.5).
- **5.3 parts 1-3 done (19 Dec):** `search-engine/extraction/`: page.py (download: 10 s per wait, 2 MB, html only), text.py (our own cleaner, keeps commands and code spaces), safe.py (SSRF: checks the real IP before every connection, also after redirects; no file:// or ftp://). 31 tests. Our cleaner was chosen over trafilatura 2.4.0: on 6 pages trafilatura lost the pg_stat_replication query on Percona with 4 settings. Known limits: the 10 s is per wait, so a very slow site can take longer in total; no JavaScript pages; no PDFs; some advert lines stay.
- **5.3 done (19 Dec):** `search-engine/web.py` joins search + read: no judging, always open the first 2 pages that work, the others keep their preview. Measured: "postgresql replication lag causes" gives 19,901 characters, too much for the 4096-token window.
- **5.4 part 1 done (19 Dec, user ran):** `search-engine/best_parts.py`: cut the pages (800 characters, whole lines, a code block is never cut and stays with the line before it), embed with nomic, cosine question against each piece, keep the best until 5,000 characters, back in page order. Measured by the user: "how to check postgresql replication lag query" 40,594 to 5,284 characters, all SQL whole. 40 tests. Known limits: menu and author lines still take some room; a command that the site does not mark as code can still be cut between its lines; sources can disagree with each other.
- **Next step:** 5.4 part 2: a minimum score, so the web step can say "nothing useful". Measure good and nonsense questions first, do not copy the 0.66 from Phase 3. Then part 3: hidden instructions in web pages.
- **Later (from 008):** old incident ending told as today's still happens (b08 "for 25 minutes"); repeated runs needed for small differences; a bigger model for Hermes not tested; Ollama stopped once on Kaggle with a clean exit, cause unknown.
- **Old plan line:** pgvector — separate container `localmind-pg` (pgvector/pgvector:pg17, port 5433, volume localmind-pgdata) + `psycopg[binary]==3.3.9`; table chunks(vector(768)) + status filter + compare with brute force + hnsw index. Then FAISS (short: Flat vs IVF nprobe), then Chroma run, then 3.6 gold set.
- **Pace (user, Thu 3 Dec):** move faster — goal is to know, run and explain each piece; system design revision later.
- **Learned today (interview):** batching / throughput vs latency / continuous batching; scale techniques (paged KV, prefix caching, prefill/decode disaggregation, speculative decoding, TP/PP/EP, FP8, routing — public techniques only, not company internals); speculative decoding (draft + verify in one pass); prefill = compute-bound, decode = memory-bound (user mixed them up once — re-check); KV cache saves recompute, NOT weight reads; Q not cached.
- localbench `--gpu-layers` ✅ done (53 tests pass; Windows smoke run ngl=0: decode 10.3 tok/s). Parrot: run `git pull` then tests: `cd inference-lab/benchmarks && .venv/bin/python -m pytest -q` (create venv first if missing — see benchmarks README).
- **Lessons covered today (for interview):** layers (36 = attention+FFN blocks; embedding/output outside), RoPE vs sinusoidal vs learned positions (RoPE = Su et al. RoFormer 2021, popularised by LLaMA), FP16 vs BF16 (range vs precision; BF16 = Brain Float, Google Brain), block quantization maths (scale per 32 weights → 8.5 bits for Q8_0), kernels, VRAM vs RAM, compute capability.
- **Windows gotcha:** port 8080 is held by a company `AgentService` → do NOT kill it; use `$env:LLAMACPP_PORT="8091"` (localbench reads env vars, not `.env`).
- **Phase 1 lessons the user can explain:** Ollama vs llama.cpp, tokens, prefill vs decode, autoregressive loop, attention vs weights cost, memory-bound decode, quantization, GGUF (≠ safetensors), TTFT ≈ prompt/prefill speed, KV cache + memory estimate, fair benchmarking. All in [Experiment 001](docs/experiments/001-ollama-vs-llamacpp-q4-vs-q8.md) §9.
- **Skipped on purpose:** Windows benchmark run (older CPU, no memory columns on Windows; not worth the time before the interview).
- **Found 2026-12-01:** on BATTERY decode fell ~11 → ~7.4 tok/s on both engines (governor `powersave`). Benchmark now records power state; only compare plugged-in runs.
- **Gotcha:** GitHub "latest" llama.cpp release (v1.1.0) has no binaries — pick the newest `bNNNN` release with `llama-*-bin-win-cpu-x64.zip` (Linux: `ubuntu-x64`)

## Status board

| # | Block | Status | Machine | Notes |
|---|---|---|---|---|
| 0 | Plan captured (PLAN.md, CLAUDE.md, PROGRESS.md) | ✅ done | Windows | 2026-11-30 |
| 1.1 | Machine inspection — Windows work | ✅ done | Windows | see below |
| 1.1b | Machine inspection — Parrot OS home | ✅ done | Parrot | 2026-12-01, see below |
| 1.2 | Repo skeleton + README/ARCHITECTURE/ROADMAP/.env.example + ADR-0001 | ✅ done | Windows | 2026-11-30 |
| 1.3 | GitHub repo created + first push | ✅ done | Windows | `.gitattributes` forces LF for Linux |
| 1.4 | llama.cpp installed + Q8_0 model pulled | ✅ done (Windows + Parrot) | Windows | user approved both downloads |
| 1.5 | Benchmark script (Ollama + llama.cpp → JSON/CSV) + tests | ✅ done | Parrot + Windows | code on Parrot; **38 unit tests pass** on Windows (pytest 8.4.2, Python 3.13.7) |
| 1.6 | First measured run + Q4_K_M vs Q8_0 | ✅ done | Parrot | 2026-12-01, plugged in, 48 requests — see Results log |
| 1.7 | Analysis doc: Ollama vs llama.cpp + interview Q&A | ✅ done | Windows | [docs/experiments/001](docs/experiments/001-ollama-vs-llamacpp-q4-vs-q8.md) + [benchmarks/README](inference-lab/benchmarks/README.md) |
| 2.1 | GPU check (nvidia-smi, nvcc, torch, VRAM, compute cap.) | ✅ done 2026-12-01 | Colab/Kaggle T4 | Tesla T4, driver 580.82.07 (supports CUDA ≤13.0), nvcc 13.0.88, torch CUDA 13.0, 15360 MiB (torch sees 14.6 GiB), compute cap **7.5** (no BF16, no FlashAttn2/Marlin), host 2 vCPU Xeon 2.0GHz, 12 GiB RAM, no swap. First try: Colab gave CPU-only runtime (good "no driver" diagnosis lesson). Kaggle = 30 h/wk, option T4 x2 → real multi-GPU for 2.6 |
| 2.2 | Ollama on GPU, same Q4/Q8 blobs (verify sha256) → localbench CPU vs GPU | ✅ done 2026-12-01 — [Experiment 002](docs/experiments/002-cpu-vs-gpu-ollama-t4.md), raw in `inference-lab/results/20261201-141619-kaggle-t4/`, cells in `gpu-and-quantization-lab/cuda/kaggle-cells-2.1-2.2.md` | **Kaggle T4** (GPU0 only via CUDA_VISIBLE_DEVICES=0; Ollama 0.40.16 pinned) | blobs SAME on 3 machines. Medians: Q4 short TTFT 57ms / prefill 1412 / decode 65.2; Q4 long 256ms / 2160 / 57.4; Q8 short 56ms / 1311 / 50.3; Q8 long 243ms / 2309 / 46.1. VRAM peak Q4 2191 / Q8 3491 MiB; util 97%; power peak 69.2 W of 70 W cap. Findings: decode 6× (Q4) / 7.6× (Q8) vs laptop; prefill ~31×; Q4→Q8 decode only 1.30× slower on GPU (1.65× CPU); Q8 prefill = Q4 prefill on GPU; decode drifts down run-to-run (hypothesis: 70 W power cap throttling); first Q8 request 14.8 s (warm-up, discarded). Kaggle gotchas: `!cmd &` not allowed → subprocess.Popen; no /content → /kaggle/working; session reset kills `ollama serve` (ConnectionRefused) |
| 2.3 | llama.cpp CUDA build; offload 0 / half / all layers → VRAM vs speed | ✅ done 2026-12-02 | Kaggle T4 | decode 8.4 → 11.3 → 15.1 → 23.2 → 61.9 tok/s (ngl 0/9/18/27/99); VRAM 223 → 2193 MiB; "times add up" model within 5%; KV exactly 144 MiB; 37 layers = 36 + output head |
| 2.4 | Batching: `--parallel N` concurrent requests → throughput vs latency | ✅ done 2026-12-02 — [Experiment 004](docs/experiments/004-batching-t4.md) | Kaggle T4 | 1→32 users: total 83→466 tok/s (5.6×), per user 86→17, TTFT max 43 ms→1.7 s, +144 MiB VRAM per user (= KV cache). Jump 8→16 (kernel-switch hypothesis). Unexplained 86 vs 62 tok/s single-user (clock hypothesis). CPU: 2 slots = 1.04×. Raw zip lost (session ended) → console output kept |
| 2.5 | GPTQ + AWQ (official Qwen2.5-3B-Instruct-GPTQ-Int4 / -AWQ) via vLLM | ✅ done 2026-12-02 — [Experiment 005](docs/experiments/005-gptq-awq-fp16-vllm-t4.md) | Kaggle T4 | + FP16 baseline on same engine. Marlin used on T4 (prediction wrong). FP16 throttled to 315 MHz. GPU clock log now part of every GPU run |
| 2.6 | Tensor parallelism — 1 vs 2 T4 GPUs (vLLM --tensor-parallel-size) | ✅ done 2026-12-02 — [Experiment 006](docs/experiments/006-tensor-parallelism-2x-t4.md) | Kaggle T4 x2 | 1.51× single user, 1.32× at 32 users, KV 2.1×; link PHB (no NVLink); clocks higher at TP=2 |

## Machine facts (measured, not assumed)

### Windows work machine — inspected 2026-11-30
| Item | Value |
|---|---|
| CPU | Intel Core i7-8650U @ 1.90GHz — 4 cores / 8 threads (laptop, AVX2) |
| RAM | 15.8 GB total, ~4.2 GB free at inspection time |
| Disk | C: 46.6 GB free · E: 47.6 GB free |
| GPU | Intel UHD 620 (integrated) — **no NVIDIA, no CUDA** |
| Python | 3.13.7 |
| Docker | Docker Desktop installed (Compose v2.34.0) — engine **stopped** at inspection |
| WSL | only `docker-desktop` distro (stopped) — no Ubuntu |
| Ollama | **0.40.18 installed**; models: `qwen2.5:3b` (1.9 GB), `nomic-embed-text` (274 MB) |
| llama.cpp | **b12864** prebuilt win-cpu-x64 in `inference-lab/llama-cpp/bin/` (git-ignored), sha256 `758FC7C4…61F0` |
| Q4 file | `qwen2.5:3b` → blob `sha256-5ee4f07c…`, **1.80 GiB** (Ollama shows "1.9 GB"), header `GGUF` → llama.cpp can load it directly |
| Q8 file | `qwen2.5:3b-instruct-q8_0` → blob `sha256-4420ccb0…`, **3.06 GiB** (Ollama shows "3.3 GB"), quantization Q8_0, 3.1B params |
| git | yes · `gh` CLI: no |

### Parrot OS home machine — inspected 2026-12-01
| Item | Value |
|---|---|
| OS | Parrot Security 6.3 (lorikeet), kernel 6.12.12-amd64 |
| CPU | Intel Core i7-1185G7 @ 3.00GHz — 4 cores / 8 threads (laptop) — **AVX2 + AVX-512** |
| RAM | 15 GiB total, ~8.0 GiB available at inspection · **no swap** (out-of-memory = process killed, not slowed) |
| Disk | 136 GB free on / (nvme) |
| GPU | Intel Iris Xe (integrated, TigerLake) — **no NVIDIA, no CUDA** |
| Python | 3.11.2 |
| Docker | 28.1.1 · Compose v2.35.1 |
| Ollama | **0.40.16** (Windows has 0.40.18 — record version with every result) |
| Models | `qwen2.5:3b` (Q4_K_M, 1.9 GB) ✅ · `qwen2.5:3b-instruct-q8_0` (Q8_0, 3.3 GB) ✅ pulled 2026-12-01 |
| llama.cpp | **b12864** (commit 2924a0e26) `llama-b12864-bin-ubuntu-x64.tar.gz` in `inference-lab/llama-cpp/bin/` (git-ignored), sha256 `adc3beb0…1db03`; ships per-CPU backends (`libggml-cpu-*.so`), best one picked at load |
| Blobs | Q4 `sha256-5ee4f07c…`, Q8 `sha256-4420ccb0…` — **same hashes as Windows** → byte-identical weights on both machines |
| git | yes · `gh`: no |

### 🏠 AT HOME — do these steps in order (Parrot OS)

**Step 1 — get the project**
```bash
cd ~ && git clone https://github.com/ianMuchesia/localmind.git && cd localmind
```

**Step 2 — check the machine** (run the inspection script below, copy the output)

**Step 3 — open Claude Code inside `~/localmind` and say "continue"**, then paste the output from Step 2.
Claude will look at your RAM/GPU and then guide the installs (Ollama, the two Qwen models, llama.cpp).
Do not install anything big before Claude has seen the machine facts.

Inspection script:
```bash
echo "--- CPU"; lscpu | grep -E 'Model name|^CPU\(s\)|Thread|Flags' | cut -c1-200
echo "--- RAM"; free -h
echo "--- DISK"; df -h / $HOME
echo "--- GPU"; lspci | grep -iE 'vga|3d|nvidia'; nvidia-smi 2>/dev/null || echo "no nvidia-smi"
echo "--- TOOLS"; python3 --version; docker --version; docker compose version; ollama --version; ollama list; which llama-cli llama-server git gh
```

## Decisions log
- [ADR-0001](docs/decisions/0001-phase1-inference-engines-and-model.md) — Ollama + llama.cpp on **byte-identical** GGUF (llama.cpp loads Ollama's blob files); Qwen2.5-3B-Instruct; Q4_K_M vs Q8_0.

## How the benchmark works (localbench)
- `config.toml` = the experiment (shared); env vars = the machine (`.env.example`).
- Only one engine holds a model in RAM at a time (Ollama unloaded via `keep_alive: 0`; our llama-server started/stopped per model).
- Random ID at the start of the system message defeats the prefix cache; `max_cached_tokens` in the summary proves it (~3–5).
- llama-server flags copied from Ollama's own runner: `-c 4096 -np 1 -t 4 -b 512 -ub 512`.
- Warm-up excluded, median of N runs. JSON (everything incl. answers) + runs.csv + summary.csv. Server logs git-ignored (contain local paths).
- **Discovered:** Ollama 0.40.16 runs a bundled llama-server fork (`0.9.0-dev`, commit 6c01da627) with `--load-mode none` (no mmap → ~2.0 GB anonymous) vs upstream llama.cpp b12864 mmap + AVX-512 repack (~1.5 GB anon + ~1.8 GB file-backed).
- **Windows caveat:** memory/power columns come from Linux `/proc` + `/sys` → blank on Windows (code degrades, doesn't crash).

## Q&A the user has asked (interview material)
- **Study notes:** [docs/interview-notes/phase1-notes.md](docs/interview-notes/phase1-notes.md) — prefill/decode, KV cache, prefix cache, GGUF, KV maths + GQA, Linux memory (mmap/repack/anon vs file), machine specs.
- **Why download a second Qwen?** Same model, different precision. Have Q4_K_M (~4.5 bits/weight, 1.9 GB); need Q8_0 (~8.5 bits, ~3.3 GB) to measure what quantization costs/buys. Comparing two *different* models wouldn't isolate the quantization effect.

- **What is an ADR?** A short note recording one decision + why + what we rejected. So in the interview you can explain decisions instead of "Claude picked it".
- **Q4 vs Q8 sizes?** Q4 = 1.9 GB (~4 bits per number), Q8 = 3.3 GB (~8 bits per number). Same model, two "photo qualities".

## How the user likes explanations
**RULE (user correction 2026-12-02): Claude writes and pushes code; the USER runs tests, benchmarks, smoke runs and Kaggle cells. Give paste-ready commands, don't run them yourself.**
Simple English. Short. One idea at a time. Stop and let them ask. Don't rush or be robotic: mentor tone, analogies, and let the user run commands themselves so they *see* results (not only Claude's runs).

## Open questions
- FP16 on vLLM at full clocks (Exp 005 F1 was throttled) — re-run FP16 alone on a cool GPU if time allows.
- GPTQ vs AWQ with alternating order (Exp 005 F3).

## Results log
_(measured results only — link to files in inference-lab/results/)_

### 2026-12-01 — Parrot, plugged in — [20261201-023443-parrot-home](inference-lab/results/20261201-023443-parrot-home/summary.csv)
Qwen2.5-3B-Instruct · Ollama 0.40.16 vs llama.cpp b12864 · ctx 4096 · 4 threads · 128 max tokens · 1 warm-up + 5 runs (median) · cached tokens ≤ 6 (cache defeated) · AC power start and end

| engine | quant | prompt (tokens) | TTFT ms | prefill tok/s | decode tok/s | anon / file MiB |
|---|---|---|---|---|---|---|
| ollama | Q4_K_M | short (67) | 1001 | 63.3 | 10.93 | 2066 / 16 |
| llamacpp | Q4_K_M | short (66) | 964 | 64.6 | 10.83 | 1517 / 1853 |
| ollama | Q4_K_M | long (506) | 7352 | 68.6 | 10.39 | 2229 / 16 |
| llamacpp | Q4_K_M | long (507) | 7345 | 68.4 | 10.49 | 1673 / 1853 |
| ollama | Q8_0 | short (68) | 1612 | 39.0 | 6.63 | 3356 / 15 |
| llamacpp | Q8_0 | short (66) | 1609 | 39.1 | 6.62 | 249 / 3146 |
| ollama | Q8_0 | long (507) | 12905 | 39.1 | 6.44 | 3515 / 15 |
| llamacpp | Q8_0 | long (506) | 12654 | 39.7 | 6.47 | 401 / 3146 |

Findings (measured): engines tie within ~1–4% → same core maths, differences are settings/memory. Q4→Q8 decode 10.9→6.6 = **1.65× slower** vs file-size ratio 1.70× → memory-bound prediction holds. TTFT grows ~linearly with prompt length (prefill tok/s roughly constant). Decode slightly slower with long prompt (bigger KV cache to read). llama.cpp repacks Q4_K (1265 MiB CPU_REPACK) but **not Q8_0** (anon only 249 MiB). Run-to-run spread mostly < 2%.
Unexplained (hypotheses only): prefill also ~1.64× slower for Q8 (expected compute-bound, less sensitive to size); anon memory grows ~160 MiB with the long prompt (lazy page allocation of compute/KV buffers?).

### 2026-12-02 — Kaggle T4, batching — [20261202-100555-kaggle-t4-batch](gpu-and-quantization-lab/batch-inference/results/20261202-100555-kaggle-t4-batch/summary.csv)
llama.cpp 2924a0e CUDA · Q4_K_M · ngl 99 · 4096 ctx per slot · short prompt · 1 warm-up + 3 rounds (median). Full analysis: [Experiment 004](docs/experiments/004-batching-t4.md).

| users | total tok/s | × | user tok/s | TTFT max ms | VRAM MiB |
|---|---|---|---|---|---|
| 1 | 83.5 | 1.00 | 85.9 | 43 | 2193 |
| 2 | 135.5 | 1.62 | 70.9 | 84 | 2339 |
| 4 | 183.3 | 2.20 | 48.7 | 155 | 2627 |
| 8 | 211.4 | 2.53 | 28.6 | 324 | 3207 |
| 16 | 421.8 | 5.05 | 30.3 | 758 | 4361 |
| 32 | 466.1 | 5.58 | 17.1 | 1706 | 6665 |

### 2026-12-02 — Kaggle T4, vLLM 0.34.0 — [20261202-132158-kaggle-t4-vllm](gpu-and-quantization-lab/vllm-quant/results/20261202-132158-kaggle-t4-vllm/summary.csv)
Analysis: [Experiment 005](docs/experiments/005-gptq-awq-fp16-vllm-t4.md). Clocks in `gpu_log_2.5.csv`.

| model | decode short tok/s | TTFT short ms | weights GiB | max users @4096 | 32 users total tok/s | SM clock (median) |
|---|---|---|---|---|---|---|
| GPTQ-Int4 | 87.7 | 38 | 1.95 | 69.5 | 1096 | 1170 MHz |
| AWQ | 80.4 | 40 | 1.95 | 69.5 | 916 | 1020 MHz |
| FP16 | 9.3 (throttled) | 62 | 5.79 | 42.0 | 600 | 315 MHz |

### 2026-12-02 — Kaggle 2×T4, tensor parallelism — [20261202-140713-kaggle-t4x2-vllm](gpu-and-quantization-lab/vllm-quant/results/20261202-140713-kaggle-t4x2-vllm/summary.csv)
Analysis: [Experiment 006](docs/experiments/006-tensor-parallelism-2x-t4.md). GPTQ-Int4, vLLM 0.34.0, GPUs linked via PHB (PCIe).

| | TP=1 | TP=2 |
|---|---|---|
| decode short tok/s | 89.7 | 135.6 |
| 32 users total tok/s | 1126 | 1485 |
| weights per GPU | 1.95 GiB | 0.97 GiB |
| max users @4096 | 70 | 148 |
| SM clock (median) | 1230 | 1335 / 1440 |
