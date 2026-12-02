---
id: RUN-003
title: Restarting callback-worker
type: runbook
version: 2
updated: 2026-08-20
status: current
---

# Restarting callback-worker

## When to use this

- The `callbacks.incoming` queue keeps growing and callback-worker pods show errors or no progress.
- Callbacks are received (rows appear in the `callbacks` table) but `processed_at` stays empty.
- After the PartnerNet shared secret is rotated (callback-receiver needs a restart too, see RUN-007).

## Steps

1. Check the current state: `kpctl status callback-worker`. Note how many pods are running and how often they restarted.
2. Look at the last logs before restarting, so evidence is not lost: `kpctl logs callback-worker --since 15m > worker-logs.txt`.
3. Restart: `kpctl restart callback-worker`.
   - kpctl restarts the pods one at a time, so callbacks keep being processed during the restart.
   - Messages that were being processed are put back on the queue by RabbitMQ and processed again. This is safe because processing is idempotent (the same callback cannot change a transaction twice).
4. Watch the queue: it should start to shrink within 1 to 2 minutes.

## If the queue does not shrink

- Pods restart again and again (CrashLoopBackOff): the problem is in the code or the configuration, not a stuck process. Check the last deploy and consider a rollback (RUN-002).
- Messages go to `callbacks.incoming.dlq`: they fail 5 times each. Read a few of them (RUN-005) before doing anything else.

## Old method

Before August 2026 this was done with `kubectl delete pod` in the old namespace `payments`. That method is retired; see the note in RUN-004.
