# Experiment 008 — our engine vs LangGraph vs Hermes, 60 new requests

Date: 18 Dec 2026. Platform: Kaggle, T4 (GPU 0 only), Ollama 0.40.16. Code: commit `542f669`.
Results: [agent-runtime/evaluation/results/compare/](../../agent-runtime/evaluation/results/compare/)
(one `.jsonl` per run with every prompt and reply, and a readable `.md`).

## 1. The problem

Is our own state machine as good as a framework (LangGraph) and as a ready-made agent (Hermes)
on our documents? It was measured on **new** requests, so that our earlier fixes could not have been tuned to them.

## 2. The set-up (the same for all three)

| | |
|---|---|
| Requests | 60 new ones (`requests_compare.jsonl`): 20 questions, 20 investigations, 10 vague, 10 not in the documents. Written by a separate agent that read only the documents, never our old exams. Checked by script only (ids, documents exist and are current, first `must` text is in the listed documents, no copies of old exams). |
| Documents | the 97 current documents (old versions left out for all three) |
| Model | `qwen3:4b-instruct` (no thinking mode), temperature 0. Hermes: the same weights with a 64,000-token window (`qwen3-4b-instruct-64k`), because Hermes refuses a smaller window |
| Grader | the same code for all three, no judge model (`compare_eval.grade`). Answer: says the `must` facts, nothing from `must_not`, cites a right document, cites no unknown id. Vague: asks back. Not in docs: "I don't know". |

How each engine works:
- **Ours**: our code decides the steps (classify → plan → retrieve → verify → write). The model only fills in.
- **LangGraph**: the same steps (same handlers, same prompts); LangGraph walks them instead of our engine.
- **Hermes v1.0.6** (commit `bfc3c81`): the **model** decides the steps. It got only its file tools (search, read)
  on a throwaway copy of the documents. No web, terminal, memory, skills, telemetry or API keys. At most 15 tool rounds,
  told to finish at 180 s, stopped at 300 s.

## 3. Results (measured)

| | ours | LangGraph | Hermes |
|---|---|---|---|
| questions | 11/20 | 11/20 | 0/20 |
| investigations | 14/20 | 15/20 | 0/20 |
| vague (asked back) | 9/10 | 9/10 | 5/10 |
| not in docs ("I don't know") | 10/10 | 10/10 | 10/10 |
| **all** | **44/60** | **45/60** | **15/60** |
| facts right (a+b) | 25/40 | 27/40 | 0/40 |
| right document (a+b) | 27/40 | 27/40 | 0/40 |
| invented command | 1 | 1 | 0 |
| tool / step used | 60/60 | 60/60 | **0/60** |
| seconds, middle / longest | 1.4 / 87.1 (first request, includes model load) | 1.0 / 11.3 | 2.2 / 5.2 |
| asked twice (6 requests): same steps, same answer | 6/6, 6/6 | not run | 6/6, 6/6 |

GPU 0 peak memory during the Hermes run (64k window): 12,245 MiB of 15,360.

## 4. What the numbers mean

**Ours vs LangGraph: the engine makes no difference.** In all 60 requests both engines sent the model exactly the same
prompts. In 18 requests the model's last (long) reply came back slightly different, and in one (b08) that changed
pass/fail: ours wrote "verify the configuration", LangGraph wrote "roll back", and only "roll back" is in `must`.
So the 44 vs 45 is noise from the model, not the engine. The same prompt gives a slightly different reply at
temperature 0 on a GPU. A likely cause (not proven) is Ollama reusing the cached start of the previous prompt: the log
shows `cached n_tokens = 2887` of 2902.

**Hermes: 0 tool calls in 60 requests.** It answered "I don't know" (48) or "NEED DETAILS" (12) without opening a
single document. Its 15 passes are only the requests where not reading was the right answer. Checks on Kaggle:
1. The `file` toolset was enabled and everything else disabled (`hermes tools list`).
   We did not see the exact tool list inside a request (the saved session stores only a fingerprint of it), so a
   setup problem is unlikely but not ruled out. Check 3 shows that the model alone also skips the tools.
2. The model alone, with a short question and one tool, **did** call `search_files`.
3. The model alone with **our instructions** (with or without Hermes' 11,102-character system prompt): "I don't know"
   and no tool call.
4. Instructions changed to "Always start by calling search_files … Never answer before you have read at least one
   document", and rule 5 limited to "only AFTER you searched": still "I don't know" and no tool call, on 2 requests
   that are not in the exam.

So, with this 4B model and these instructions, Hermes does not work: the model chooses not to search, and nothing in
Hermes forces it to. Our engine cannot have this failure: the code always searches before the model writes.

## 5. Limitations

- This is a weak test of Hermes itself: one small model and instructions we wrote. It says "Hermes with this model",
  not "Hermes is bad".
- One model (4B). A larger model would probably use the tools; that was not tested (one Kaggle session was the limit).
- We did not try instructions without the exact "I don't know" sentence, or many other wordings.
- `must` is a plain text search: a short alternative (e.g. "300") can match by accident; a correct answer in other
  words fails. Failures were not all read by hand.
- 60 requests, one run each (6 repeated). One point between two engines is noise (see b08).
- Ollama stopped once during the session with a clean exit ("cleaning up before exit"); the reason is not known.
  It did not stop during the graded runs.
- The "unseen" property holds only once: anything we change after reading these results is tuned on them.

## 6. Trade-offs

1. **Code decides vs model decides.** Our engine is predictable and works with a small model, but it only does
   what we wrote. Hermes can do things we did not plan for, but only if the model is strong enough to choose well;
   with a weak one it fails quietly and still looks confident.
2. **Own engine vs framework.** LangGraph gave the same results, but needed our rules added (allowed moves, visit
   limit, retry) — see Experiment 007. Its value is the ecosystem (checkpointers, studio), not better answers.
3. **Window size vs memory.** Hermes needs 64k tokens: about 12 GB of GPU memory for a 2.5 GB model. Our engine uses a
   4,096-token window per call.

## 7. Failure scenarios seen

- The model skips the tool and answers "I don't know" (Hermes, 60/60).
- The same prompt gives a different reply (18/60 final replies), so a single run cannot prove a small difference.
- An old incident's ending told as today's ("for 25 minutes", b08, ours): the known problem is still there.

## 8. Interview questions

**Q: Why build your own state machine when LangGraph exists?**
A: On the same 60 new requests they scored 44 and 45, and every prompt was identical. The difference was model
noise. Our engine has the rules we need built in (allowed moves, visit limit, retry, saving after each step); LangGraph
needed them added. Both are fine — I keep ours as main and LangGraph as a tested alternative.

**Q: Why did Hermes score 15/60?**
A: It never opened a document. The tools were enabled, and the model alone can call a tool, but with our instructions
the 4B model chose to answer "I don't know" straight away, even when told to search first. In an agent where the model
picks the steps, a small model can skip the most important step. In our engine the code always searches first.

**Q: Temperature 0 — why did the same prompt give different answers?**
A: GPU arithmetic is not perfectly repeatable; for example reusing a cached prompt start can change the numbers
slightly, and over a long answer one different token changes the rest. So compare engines with repeated runs,
not one.

**Q: How did you keep the test fair?**
A: Same model, documents, requests and grader for all three. The questions were written by a separate agent that
never saw our old exams, and I did not read them before the run. The instruction change for Hermes was general and
tested on requests outside the exam.
