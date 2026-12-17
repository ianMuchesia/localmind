# Review: whole runbooks + clean report prompt (Kaggle T4, 2026-12-17)

Run: `agent-20261217-124907-e2e-b-fix2-qwen2.5_3b.json` (full prompts in the `-traces.md` next to it), commit 239f728. Compared with the run before the fixes (commit 5fb4d8b, same 15 requests).

- **Measured (rule grader):** 15/15 (before: 15/15), 0 NOT GROUNDED, median 5.9 s (before: 6.3 s). The grader cannot see the differences below.
- **Review (Claude read all 15; a judgment, not a measurement).** One run each, on an exam we have seen. Both fixes were tested together, so their effects are not separated.

| Problem | Before | After |
|---|---|---|
| Wrong command | b12 (`maintenance on`) | b12 fixed (`maintenance off`). New: b10 invents `kpctl mq restart callback-worker` |
| Prompt text leaked | b08 | none |
| Another incident mixed into the summary | b07 | none |
| Old incident's facts told as today's | b02, b03, b09, b10, b13, b14, b15 | b04 (9,000 users, 2 h 10 min), b09 (0.5%), b11 ("5 hours to respond"), b13 (small: "complaints escalated") |
| Cause stated as fact without evidence | b15 (`metadata` bug) | b15 (says the shared secret was rotated; nobody said that) |
| Steps that don't fit | b02, b09, b11 | b02 (restart again), b09 (**worse:** steps 2 to 5 are for KP-4012; it now gets all of RUN-006) |

**Command check (measured by code):** for each report, every text in backticks was searched in the sources and request the model was given. 14/15 reports have none missing. The only miss is the invented command in b10, which is in no document. This check would not have caught the old b12, because the wrong command was in its sources.
