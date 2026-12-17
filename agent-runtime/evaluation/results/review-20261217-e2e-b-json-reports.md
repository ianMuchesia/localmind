# Review: the 15 investigation reports with forced JSON (Kaggle T4, 2026-12-17)

Run: `agent-20261217-120138-e2e-b-enum-qwen2.5_3b.json`, code at commit 5fb4d8b, qwen2.5:3b via Ollama on a Kaggle T4.

- **Measured (rule grader):** 15/15 passed (2026-12-16 with text reports: 4/15). 0 NOT GROUNDED (was 10/15). Median 6.3 s.
- **Limits of that number:** the exam had been seen before, and the grader only needs one right doc id in the report. It does not check whether the text is true.
- **Review (Claude read all 15; a judgment, not a measurement).** b12, b07, b03, b08, b09 and b11 were checked against the docs. The others were compared with the request and the cited incident only.

## Problems found

| Problem | ids |
|---|---|
| **Wrong command.** To switch maintenance mode OFF it says to run `kpctl gateway maintenance on` | b12 |
| **Prompt text leaked:** the summary is "Every part has" | b08 |
| **Summary mixes in another incident** (INC-006, DNS change); the cause and the steps are right (INC-004) | b07 |
| **Old incident's numbers or facts told as today's** | b02 (18,000 messages; user said 6k), b03 (300 merchants; user said 50 shops), b09 (0.5%; user said 3%), b10 ("the sweeper handled the rest"), b13 (40 merchants, 3 hours), b14 (3,000; user said 2.5k), b15 (the old `metadata` bug stated as today's cause) |
| **Steps that don't fit** | b09 step 2 (shared secret: that is KP-4012, not KP-4013), b11 step 2 (scaling, with a command that is for scaling up), b02 step 3 (restart again; the user had already restarted twice) |

No report cites an id that was not in its evidence (the enum prevents that). No clear swapped id was seen.

## Why b12 went wrong: retrieval, not only the model

RUN-014 is stored as two chunks. `RUN-014#0` ("Switching on") ranked 1 and was sent to the model. `RUN-014#1` (labelled "Safety check", but it also holds "Switching off" with `kpctl gateway maintenance off`) ranked **6**, and we only send 5. The only maintenance command in the evidence was the `on` one, so the model used it.

| Chunk | Rank by meaning | Rank by words (BM25) | RRF points | Final rank |
|---|---|---|---|---|
| INC-021 Timeline (OTP cleanup job, off-topic) | 3 | 9 | 0.0304 | 5 (sent) |
| RUN-014#1 (the needed one) | 10 | 5 | 0.0297 | 6 (not sent) |

(Ranks measured on the laptop, 2026-12-17, hybrid search over the 192 current chunks.)

- The 2026-12-16 text report said `maintenance off`. The evidence had the same doc ids, so that command was probably a lucky guess and not read from a source.
- A check that "every command must exist in the cited source" would **not** catch this: `kpctl gateway maintenance on` does exist in RUN-014 and INC-012.

Evidence was re-created on the laptop with the same request; its doc ids match the Kaggle run.
