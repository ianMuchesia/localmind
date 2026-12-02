---
id: RUN-016
title: Handling a RabbitMQ queue backlog
type: runbook
version: 2
updated: 2026-10-10
status: current
---

# Handling a RabbitMQ queue backlog

## Symptoms

The CallbackQueueBacklog alert: `callbacks.incoming` has more than 1,000 messages for 5 minutes. Users wait for top-ups.

## Steps

1. Are consumers connected? `kpctl mq consumers callbacks.incoming`. Zero consumers means callback-worker is down: restart it (RUN-003).
2. Consumers connected but slow? Check the database: slow writes make the worker slow. Scaling callback-worker beyond 8 replicas makes it worse (RUN-013).
3. Is RabbitMQ itself healthy? `kpctl mq health`. A memory alarm on RabbitMQ blocks all publishers (INC-022).

## Never purge this queue

Do **not** run `purge` on `callbacks.incoming`. Each message is a real payment result. Purging means those transactions only get settled later by the sweeper, and the reason for the backlog stays unknown. If messages are poison (they crash the worker), let them go to the dead-letter queue and handle them with RUN-005.
