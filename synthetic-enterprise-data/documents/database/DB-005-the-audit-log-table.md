---
id: DB-005
title: The audit_log table
type: database
version: 1
updated: 2026-02-20
status: current
---

# The audit_log table

## Why it exists

Every change made by a person (not by a service) must be traceable: who did what, when and why.

## Columns

`id`, `actor` (the staff email), `action`, `target` (for example a user ID), `reason`, `ticket`, `created_at`.

## What must be logged

- Unlocking an account (RUN-011).
- Running the pending-sweeper by hand (RUN-009).
- Reprocessing dead-letter messages (RUN-005).
- Any change approved under POL-002 exceptions.

## Rules

- Rows are never updated or deleted.
- Kept for 7 years (POL-005).
