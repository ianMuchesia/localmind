# Phase 4 notes: my own agent (state machine)

Short notes for the interview. Simple words. Numbers are measured unless it says otherwise.

## 1. In one minute

> I built an agent that helps engineers investigate problems. It is a **state machine**: code controls the steps, and the LLM only does small jobs inside them. It uses a local 3B model (qwen2.5:3b) and our own RAG. Every move is saved in Postgres, so a run survives a crash and can wait for a person's reply.

```text
RECEIVED -> CLASSIFY -> PLAN -> RETRIEVE -> VERIFY -> SYNTHESIZE -> DONE
               |  ^
               v  | the user replies
           NEEDS_INPUT              (FAILED can come from any working step)
```

| Step | Who does the work | Job |
|---|---|---|
| CLASSIFY | LLM + code | Question, investigation or vague? The LLM copies the details; code decides |
| PLAN | code | Which tools are allowed for this type |
| RETRIEVE | code | Hybrid search, top 5; investigations get the whole runbook |
| VERIFY | code | Is the best score at least 0.66? If not, say "I don't know" |
| SYNTHESIZE | LLM + code | The LLM fills a JSON form; code checks ids and commands |

## 2. Questions and answers

**Why a state machine and not a free agent that picks its own steps?**
A small model makes bad decisions, and free agents can loop forever. Here only listed moves are allowed and no step runs more than 3 times. Each run can be explained from its trace. The cost: it can't invent a new plan for a new kind of task.

**How do you stop the LLM from doing something wrong?**
It only suggests; code decides. Allowed moves, allowed tools, time limit, one retry, checked source ids, and a warning for commands that are not in the sources.

**What happens if the server crashes?**
The run is saved after every move, with the state (the step that works next) and the data (what we know). `resume` loads it and uses the same loop. Only the step that was cut off runs again. That is safe because our steps only read and write text. A step that sends money would need an idempotency key.

**What if the same run is continued twice, for example a double click?**
`PRIMARY KEY (run_id, step)` lets only the first one save a step. The second gets an error, its transaction is undone, and the user sees the first result. Both still did the work; only one result is saved.

**What is human in the loop here?**
If the request is vague, the agent asks and stops at NEEDS_INPUT. Nothing runs while it waits. The reply is added to the request and the same run goes back to CLASSIFY. At most 2 replies.

**How do you reduce hallucination?**
(1) No good documents = "I don't know", without calling the LLM. (2) JSON schema: every part must have sources, and only the ids we gave are allowed. (3) Code checks that text in backticks exists in the sources. (4) The user gets a warning. It is reduced, not solved.

**How did you evaluate it?**
50 requests written by a separate AI agent from the synthetic documents. A grader made of rules, not an LLM judge. Then the reports are read against the documents, because the score can't see if the text is true.

**Why Postgres for the state?**
We already used it for vectors. It gives transactions, `jsonb`, and the primary key that stops double saves. A file only works on one machine.

## 3. The best story to tell: the opposite command

1. The grader said 15/15. I still had the reports read against the documents.
2. One said: switch maintenance **off** with `maintenance on`.
3. The right document was found, but the piece with `maintenance off` was number **6**, and we send 5.
4. Fix: search with small pieces, then give the model the **whole runbook** (parent document retrieval).
5. After the fix it said `maintenance off`.

**Lesson:** when an answer is wrong, first look at what the model was given. And a perfect score only shows what the grader checks.

## 4. Numbers

| What | Result |
|---|---|
| First full exam, Kaggle T4 | 26/50, median 1.9 s |
| Investigations before forced JSON | 4/15 |
| Investigations after forced JSON | 15/15 (exam already seen; the grader doesn't check the truth) |
| Reports with old facts told as today's (by reading, not measured) | 7, then 4 after the new prompt |
| Tests | 76 pass |

The full 50 have **not** been run again after the fixes.

## 5. Three trade-offs

| I chose | I gave up |
|---|---|
| Fixed steps | Freedom to plan new kinds of work |
| A small local model: private, no cost per call | Quality: it still mixes facts |
| Whole runbooks | A longer prompt. If the wrong runbook is found, it confuses the model more (request b09) |

## 6. What still fails (say it honestly)

- Old incident facts are sometimes told as today's.
- A command without backticks is not checked. A wrong command that **is** in the sources passes.
- A FAILED run can't be resumed.
- No `user_id` yet, so no owner check. It is needed before real users (IDOR).
- A timed-out step can't be killed in Python; its thread is only abandoned.

## 7. Words to know

| Word | Meaning |
|---|---|
| Durable execution | Save after every step, so work survives a crash (Temporal, DBOS) |
| Checkpointer | LangGraph's name for saving the state |
| Idempotent | Safe to do twice |
| Upsert | Insert the row, or update it if it exists |
| Parent document retrieval | Search with small pieces, answer with the whole document |
| Constrained decoding | The model can only write tokens that fit the JSON schema |

Code: `agent-runtime/state_machine/` (states, engine, handlers, store, postgres_store). Reviews: `agent-runtime/evaluation/results/review-*.md`.
