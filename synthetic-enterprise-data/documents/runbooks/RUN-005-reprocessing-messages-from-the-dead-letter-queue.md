---
id: RUN-005
title: Reprocessing messages from the dead-letter queue
type: runbook
version: 1
updated: 2026-11-04
status: current
---

# Reprocessing messages from the dead-letter queue

## What the dead-letter queue is

When callback-worker fails to process a message 5 times, RabbitMQ moves it to `callbacks.incoming.dlq` instead of trying forever. The transaction behind it usually stays `PENDING` until someone looks.

## Step 1: understand why they failed

Never replay blindly. First read a sample:

`kpctl mq peek callbacks.incoming.dlq --count 10`

Each message shows the body and the last error. Typical errors:

- `transaction not found`: the transaction was not committed yet when the callback arrived (see INC-024). Usually safe to replay.
- `database timeout`: the database was overloaded. Safe to replay once the database is healthy.
- `validation error` or a crash trace: a bug. Do **not** replay until the bug is fixed and deployed, or the messages will just fail again.

## Step 2: replay

`kpctl mq replay callbacks.incoming.dlq --to callbacks.incoming --rate 20`

The `--rate` limit (messages per second) protects the database. Replaying is safe because callback processing is idempotent.

## Step 3: check

- The DLQ length goes to zero.
- The number of transactions PENDING for more than 10 minutes goes down.
- Log the action in the `audit_log` table with the ticket number (DB-005).
