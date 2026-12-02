---
id: INC-001
title: Callbacks rejected after PartnerNet rotated the shared secret
type: incident
version: 1
updated: 2026-01-08
status: current
---

# Callbacks rejected after PartnerNet rotated the shared secret

**Severity:** SEV-2 · **Date:** 2026-01-08 · **Status:** closed

## Summary

For 1 hour and 35 minutes every PartnerNet callback was rejected with KP-4012 (callback signature invalid). Top-ups and withdrawals stayed PENDING until the pending-sweeper settled them later.

## Impact

About 4,100 top-ups and 600 withdrawals were PENDING for up to 2 hours. No money was lost. Support received around 350 calls.

## Timeline (EAT)

- 10:00 PartnerNet switches to a new shared secret, as agreed by email the week before.
- 10:02 KP-4012 errors start. Every callback fails.
- 10:07 Alert CallbackSignatureErrors pages the on-call engineer.
- 10:25 The engineer confirms Vault already contains the new secret (it was updated on 6 January).
- 11:20 Someone notices the callback-receiver pods started on 4 January, before Vault was updated.
- 11:24 `kpctl restart callback-receiver`. KP-4012 errors stop at 11:27.
- 11:30 to 12:40 The pending-sweeper settles the stuck transactions.

## Root cause

Services read secrets from Vault only when they start. Vault was updated two days early, but callback-receiver was never restarted, so it kept checking signatures with the old secret. Our rotation process had no step saying "restart after updating Vault", and we had no way to see which secret version a pod had loaded.

## Fix

Restarted callback-receiver. The pending-sweeper settled all stuck transactions by 12:40.

## Follow-up actions

- Add a two-secret window to callback-receiver so rotation needs no exact timing (done; see RUN-007).
- Add the command `kp-secrets version` to show which secret a pod loaded (done).
- Write the rotation runbook RUN-007 with the restart step (done).
