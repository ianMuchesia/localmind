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

Some vague requests still went through as questions ("cashout not working"). Claude said the LLM would guess an answer there. I asked to trace them first. Two traces both ended in "I don't know", so Claude was wrong and we did not rebuild the classifier. Code now adds a hint to every "I don't know": tell me which system, what error, since when.

### Part B: getting honest reports (16 and 17 Dec)

| Step | What we saw | What we did | Result |
|---|---|---|---|
| 1 | Full exam: 26/50. 10 of 15 reports had no valid sources | Forced JSON: every part needs sources, only from our ids | Investigations 4/15, then **15/15** |
| 2 | 15/15, but reading showed a wrong command, old facts, leaked prompt text | Whole runbooks + one clean prompt | Those fixed; old facts 7 reports, then 4 |
| 3 | One new report invented a command | Code checks every command against the sources | Later caught 3 more, on a new request |
| 4 | We could go on tuning the same 15 | **We stopped** | Limits written down, moved on |

### Part C: my pushbacks, and what each one changed

An AI assistant (Claude) wrote most of the code. My part was to question it, choose, run the tests and say no.

| I said | What was going on | What changed |
|---|---|---|
| "Read my postmortem from the competition" | I had already suffered with a small model | Its lessons became our rules: build the exam, let code do the checks, give the small model less to do |
| "It is like a leakage, it will fumble in text we have not seen" | The check had just scored 31/31 | New requests from outside. Real score: 14/30 |
| "Hardcoding words is a dubious choice and it won't work" | The check was a list of our system names | The list was dropped. qwen copies, code decides |
| "qwen can't classify because it does not know our system" | Try 1 and 2 asked it to judge | It now only copies words that are in the request |
| "Stricter will be good" | A system name alone counted as clear enough | Now we need an error, or a symptom with a system or a scope |
| "We were getting questions right... we have started breaking it" | Claude's plan removed the first question | I said it before the test; the test agreed (22/30, questions broke). Undone |
| "Let us trace one vague that went to question" | Claude wanted another fix | The trace showed there was no danger |
| "How will you force qwen to name the sources, so code can check they exist?" | Reports had no valid sources | Sources are required in the JSON, and only the ids we sent are allowed |
| "You are doing it without showing me" | Prompts were changed without me seeing them | Every prompt and example is shown before a change |
| "We already ran it on Kaggle, why run again?" | The prompts had not been saved | Full traces are saved in every run |
| "We are doing too much for a 15" | We were polishing a seen exam | Stopped, limits written down |
| "Files are an antipattern in production" | The first plan saved runs in files | Files only to see the crash, then Postgres |

**Not every idea survived.** I suggested a tree: first question or investigation, then look for vague inside "question". We traced the vague ones first and saw it wasn't needed.

### Where the test data came from

| Exam | Who wrote it | Why | Problem |
|---|---|---|---|
| 31 requests | Claude, who also wrote the code | Quick start | Leakage: 31/31 meant little |
| 30 requests | ChatGPT, from a prompt, with invented system names | Text our code had never seen | Invented names, so only good for testing CLASSIFY. One pair of labels contradicts itself |
| 50 requests | A separate AI agent that read **only** the documents, not our code, prompts or other exams | A full end-to-end test | Used while fixing, so now it is "seen" too |

**Leakage in one line:** if the person who writes the test knows the answer key, the score lies. Every exam gets used up: once we fix things with it, it is no longer new.

The documents are all synthetic. The ChatGPT requests are test data only; the agent itself uses only local models.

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
2. **Save full traces from day one**, and trace before fixing.
3. **Use new test requests** from someone who hasn't seen the code.
4. **Change one thing at a time.** We broke this once (whole runbooks + new prompt together) to save a Kaggle run, so we can't say how much each one helped.
5. **Decide "good enough" before starting.**

### How to tell it in the interview

> "My first vague check scored 31 out of 31. I didn't trust it, because the exam and the word list came from the same place. On new requests it got 14 out of 30. So I changed the idea: the model only copies details, and code decides. That got 24 out of 30. I learned to be careful with a perfect score."

## 9. My engine vs LangGraph

Full results: [Experiment 007](../experiments/007-own-engine-vs-langgraph.md).

**In one breath:**

> "I built the agent twice, with the same steps: once on my own engine, once on LangGraph. LangGraph gave me saving, resume and waiting for free. But its defaults are loose: it followed a forbidden move, and let a loop run ten thousand steps. So the rules stay my job in both."

**Why not just use LangGraph from the start?**
I wanted to know what it does for me. Now I can name it: the loop, the checkpointer, `interrupt()`. And I know what it doesn't do: allowed moves, low limits, retries for my errors.

**When would you choose LangGraph?**
Steps that run at the same time, many agents, streaming to a chat interface, or going back to an old state. For a small fixed flow, a small engine is easier to understand and check.

**What surprised you?**
(1) A jump to a step that doesn't exist ends the run with no error. (2) After `interrupt()`, the step runs again from its first line, so an LLM call before it is paid twice. (3) If a run is continued twice, the last one wins silently.

**Was one faster?**
In memory mine was faster (about 3 ms against 6 ms). With Postgres mine was slower (about 400 ms against 100 ms), because I open a new connection for every save. Neither matters next to 20 to 100 seconds of LLM time on my laptop.

Code: `agent-runtime/state_machine/` (states, engine, handlers, store, postgres_store). Reviews: `agent-runtime/evaluation/results/review-*.md`.
