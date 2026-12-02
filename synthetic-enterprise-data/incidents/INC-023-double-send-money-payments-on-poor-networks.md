---
id: INC-023
title: Double send-money payments on poor networks
type: incident
version: 1
updated: 2026-10-21
status: current
---

# Double send-money payments on poor networks

**Severity:** SEV-1 · **Date:** 2026-10-21 · **Status:** closed

## Summary

When the app's request timed out on a slow network, the app sent the same send-money request again. The server treated it as a new payment. Some users paid twice.

## Impact

About 820 users paid twice over 9 days. All duplicates were refunded, but trust was damaged and several complaints reached the regulator.

## Timeline (EAT)

- 12 October Android 5.9.0 adds automatic retry on timeout for payments.
- 12 to 20 October Rising tickets about double payments.
- 21 October 10:00 Engineers match pairs of identical payments seconds apart.
- 21 October 16:00 Android 5.9.1 removes the retry. Duplicates refunded over the next 2 days.

## Root cause

The API did not require an idempotency key, so the server could not know two requests were the same payment. The app team added a retry without knowing payments are not safe to repeat.

## Fix

Removed the automatic retry. Refunded all duplicates.

## Follow-up actions

- `Idempotency-Key` header mandatory on all money-moving endpoints (done 5 November 2026; API-014).
- App: payments never retried automatically without the same idempotency key (done).
