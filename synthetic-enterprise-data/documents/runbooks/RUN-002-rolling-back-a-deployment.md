---
id: RUN-002
title: Rolling back a deployment
type: runbook
version: 2
updated: 2026-08-20
status: current
---

# Rolling back a deployment

## When to roll back

Roll back as soon as a deploy makes things worse: error rate up, response times up, PENDING transactions growing, or a new error code appearing. Rolling back is cheap; a long incident is expensive. You do not need permission to roll back your own deploy.

## Steps

1. Find the previous version: `kpctl history payments-service`. The second line is the version that ran before.
2. Roll back: `kpctl rollback payments-service --to 4.18.2`.
3. Watch `kpctl status payments-service` until all pods are `Ready`.
4. Check that the dashboard returns to normal within 10 minutes.

## Database migrations and rollback

kpctl does **not** undo database migrations automatically. Most of our migrations only add things (a column, an index), so the old version works fine with the new schema. If the migration removed or renamed something, the old version may crash. In that case:

- Do not run the "down" migration by hand in a panic.
- Call the on-call database engineer and decide together.

## After the rollback

- Write in `#incidents` what you saw and that you rolled back.
- If users were affected for more than 10 minutes, open an incident report (RUN-019).
