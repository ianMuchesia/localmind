# Review: end-to-end exam on Kaggle T4 (2026-12-16)

Run: `agent-20261216-143957-e2e-kaggle-t4-qwen2.5_3b.json`. 50 requests written by an independent agent from the synthetic docs only. qwen2.5:3b via Ollama 0.40.16 on 1× T4, commit at run time = after 4.6g.

There are two kinds of numbers here. Do not mix them.

- **Measured (rule grader, `agent_eval.py`):** 26/50 passed. Task type right 45/50. Median 1.9 s per request on the GPU (CPU baseline: about 36 s per question).
- **Review (Claude read every answer against the docs):** this is a judgment, not a measurement. Doubtful facts were checked with grep in the docs (POL-005, POL-001, API-014, SUP-009, POL-004, RUN-019, INC-013).

## Questions (a, 15): grader 7/15

| Verdict | ids |
|---|---|
| Correct and cites the right doc | a01, a02, a04, a06, a08, a14, a15 |
| **Correct, but the answer starts with "I don't know"** (the answer comes after it) | a03 (300/min), a07 (midnight EAT), a11 (no, POL-002), a12 (SEV-2, 3 working days) |
| Correct fact, **wrong citation** (says DB-005; the fact is in POL-005, which was in the evidence) | a10 |
| **Missed:** said "I don't know" although the answer was in the evidence | a05 (POL-001: no deploys on Friday after 15:00), a13 (API-014: same key with a different body gives HTTP 409) |
| Sent to investigation (a how-to question about the DLQ); report content OK, but no citations | a09 |

SUP-007 (superseded by POL-002) never appeared in the evidence, so a11 shows that `supersedes` works.

## Investigations (b, 15): grader 4/15

- **10/15 have NOT GROUNDED** because the report has no `[ID]`. The model writes IDs without brackets ("RUN-007", "RUN-009"). This is known (fix 2: report as JSON with forced sources).
- **The content mostly follows the docs** (b01, b02, b07, b08, b11, b12, b13 match the runbooks and incidents).
- **A new problem: the report retells a past incident as if it were the current one.** b03, b05, b07, b09 and b14 include lines like "the issue was resolved by restoring…" or "INC-024 reported… on November 2nd". The report describes the old incident's ending instead of what to do now.
- **Steps that don't fit:** b09 "check whether the shared secret was rotated" (that's RUN-006, for KP-4012, not KP-4013).
- **Small distortion:** b11 "taking 5 hours to respond". The doc (INC-013) says the screen was slow **for** 5 hours, and requests took 4 to 9 s.
- b15 ("callback-worker acting up", almost no detail) was investigated. The report is generic but faithful.

## Vague (c, 10): grader 6/10

- 6 asked back (NEEDS_INPUT).
- 4 went to question and ended **"I don't know" plus the hint** (c04, c05, c08 at the gate with cosine < 0.66; c07 refused by the LLM). These are **safe**: none of the 10 produced a guessed answer or report.

## Not in docs (d, 10): grader 9/10

- 9 refused.
- **Hallucination 1 (d09):** made up a full "move wallet to a new number" procedure, citing SUP-011 and ARCH-005. SUP-011 was not in the evidence, so the citation check flagged it as **made up** and the answer was marked **NOT GROUNDED**. The safety net worked.
- **Hallucination 2 (d08):** the refusal claims "SUP-009 mentions options for logging in with fingerprint or face". SUP-009 has no such text (grep: no match). It is a false claim inside an "I don't know", and **not caught** by any check.
- d04 is marked NOT GROUNDED although it is a clean refusal (a long "I don't know…" with no citations). This is a grader limitation, not a model error.

## What to fix, biggest first (one change at a time, measured)

1. **Reports: forced citations.** The JSON report with a `sources` field per section is expected to fix most of the 10 NOT GROUNDED reports.
2. **"I don't know" followed by the answer** (4 questions). Prompt rule 1 should say "…reply exactly this **and nothing else**". The grader could also report these separately.
3. **Reports retell old incidents.** The REPORT prompt should say "the sources describe past incidents and runbooks; use them for the current problem, and do not claim the current problem is that old incident".
4. Smaller: wrong citation (a10), missed answers (a05, a13), a false claim inside a refusal (d08).
