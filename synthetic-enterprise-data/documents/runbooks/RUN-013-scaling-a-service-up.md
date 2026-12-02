---
id: RUN-013
title: Scaling a service up
type: runbook
version: 1
updated: 2026-05-02
status: current
---

# Scaling a service up

## When

- CPU above 80% for 15 minutes on all pods of a service.
- Response times growing during a known busy period (end of month, holidays, salary days).

## How

`kpctl scale payments-service --replicas 6`

## Limits

- callback-worker: at most 8 replicas. More workers do not help if the database is the bottleneck; they make it worse.
- pending-sweeper is a CronJob and cannot be scaled; it has a 500-per-run limit instead.

## After the busy period

Scale back to the normal number written in the service README. Extra replicas cost money.
