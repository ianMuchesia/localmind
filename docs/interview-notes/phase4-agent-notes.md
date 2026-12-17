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

## 8. The journey: what we tried, what failed, what we learned

### Part A: teaching the agent to notice a vague request (16 Dec)

The problem: "payments are failing" says too little. The agent should ask, not guess. It took **five tries**.

| Try | Idea | Result | What we learned |
|---|---|---|---|
| 0 | Ask qwen for one word: question, investigation or vague | Never said "vague": **0/7** | A small model leans to one answer |
| 1 | Ask a second yes/no question: "does it name a system?" | Said "no" to **all 16** problem requests | Same problem: it leans, it doesn't judge |
| 2 | No LLM: a list of our system names in code | **31/31** on our exam, then **14/30** on new requests | **Leakage.** The same side wrote the exam and the list. A perfect score was a warning |
| 3 | qwen **copies** the details into JSON, code decides | 19/30, then **24/30** after a kinder copy check (70% of the words, not the exact phrase) | Small models copy better than they judge |
| 4 | Remove the first question, use only the JSON | 22/30, and normal questions broke | Undone. A change can fix one thing and break another |

**We kept try 3:** 24/30 on new requests, 29/31 on the old exam.

> The sentence to remember: **qwen copies, code decides.**

One vague request still went through as a question. Before "fixing" it, we traced it: the agent safely said "I don't know". So we did not rebuild the classifier. Code now adds a hint to every "I don't know": tell me which system, what error, since when.

### Part B: getting honest reports (16 and 17 Dec)

| Step | What we saw | What we did | Result |
|---|---|---|---|
| 1 | Full exam: 26/50. 10 of 15 reports had no valid sources | Forced JSON: every part needs sources, only from our ids | Investigations 4/15, then **15/15** |
| 2 | 15/15, but reading showed a wrong command, old facts, leaked prompt text | Whole runbooks + one clean prompt | Those fixed; old facts 7 reports, then 4 |
| 3 | One new report invented a command | Code checks every command against the sources | Later caught 3 more, on a new request |
| 4 | We could go on tuning the same 15 | **We stopped** | Limits written down, moved on |

### Where we lost time

| What was slow | What we changed |
|---|---|
| Tests on the laptop CPU: about 25 minutes for one exam | `--classify-only` (about 1 s per request), and Kaggle's GPU for full runs |
| One Kaggle run used **old code**: the same result twice, a wasted run | Check the commit id before every run |
| Kaggle: install error, Ollama died in the middle, clone failed | Health check cell, stop after 3 failures in a row |
| Results had no prompts saved, so we ran qwen again to see them | Every run now saves full traces: **run once, read many times** |
| Polishing one small part for too long | Set a limit: fix the cause, measure once, write the rest down |

### If I did it again

1. **Build the exam before the prompts.** We built the agent first and the exam a week later.
2. **Save full traces from day one.**
3. **Use new test requests** from someone who hasn't seen the code.
4. **Change one thing at a time.** We broke this once (whole runbooks + new prompt together) to save a Kaggle run, so we can't say how much each one helped.
5. **Decide "good enough" before starting.**

### How to tell it in the interview

> "My first vague check scored 31 out of 31. I didn't trust it, because the exam and the word list came from the same place. On new requests it got 14 out of 30. So I changed the idea: the model only copies details, and code decides. That got 24 out of 30. I learned to be careful with a perfect score."

Code: `agent-runtime/state_machine/` (states, engine, handlers, store, postgres_store). Reviews: `agent-runtime/evaluation/results/review-*.md`.
