---
id: RUN-019
title: Writing an incident report
type: runbook
version: 1
updated: 2026-02-02
status: current
---

# Writing an incident report

## When

Every SEV-1 and SEV-2 incident needs a written report within 3 working days (POL-004). SEV-3 needs a short note.

## Template

- **Summary**: two or three sentences a non-engineer understands.
- **Impact**: how many users, how long, which features.
- **Timeline**: times in EAT, from the first sign to the fix.
- **Root cause**: the real reason, not just the trigger. Ask "why" until you reach something we can change.
- **What went well / what went badly**.
- **Follow-up actions**: each with an owner and a due date.

## Blameless

Reports describe what the system and the process allowed, not who made a mistake. "The deploy tool did not show the config change" is useful; "Peter forgot" is not.
