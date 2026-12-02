---
id: INC-022
title: RabbitMQ memory alarm blocked notifications and callbacks
type: incident
version: 1
updated: 2026-10-07
status: current
---

# RabbitMQ memory alarm blocked notifications and callbacks

**Severity:** SEV-2 · **Date:** 2026-10-07 · **Status:** closed

## Summary

The `notifications` queue grew to 2 million messages after SMSBridge slowed down. RabbitMQ hit its memory limit and raised a memory alarm, which blocks **all** publishers, not only the busy queue. callback-receiver could not publish callbacks, answered HTTP 500, and PartnerNet started retrying.

## Impact

For 35 minutes callbacks failed and top-ups stayed PENDING. SMS notifications were delayed by up to 2 hours.

## Timeline (EAT)

- 19:00 SMSBridge slows down. `notifications` grows.
- 20:10 RabbitMQ memory alarm. All publishing blocked.
- 20:12 CallbackQueueBacklog does not fire (the callback queue is not growing; publishing fails instead).
- 20:25 GatewayErrorRate fires on `/partnernet` 500s.
- 20:45 Engineers move old notifications to disk-backed storage and raise memory; alarm clears.

## Root cause

One slow downstream (SMS) filled RabbitMQ's memory. Because the memory alarm is global, an SMS problem became a payments problem. The notifications queue had no length limit.

## Fix

Cleared the alarm. PartnerNet's retries delivered most callbacks; the sweeper handled the rest.

## Follow-up actions

- Length limit on `notifications`; old SMS dropped to a separate store (done).
- Alert on RabbitMQ memory above 70% (done).
- Consider a separate RabbitMQ for callbacks (planned).
