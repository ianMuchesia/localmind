---
id: RUN-007
title: Rotating the PartnerNet shared secret
type: runbook
version: 2
updated: 2026-09-25
status: current
---

# Rotating the PartnerNet shared secret

## Why we rotate

The shared secret is used to sign callbacks (API-009). It is rotated every 6 months, or immediately if it may have leaked.

## The two-secret window

callback-receiver can accept **two** secrets at the same time: `current` and `next`. This lets us rotate without rejecting callbacks.

## Steps

1. Agree a time with PartnerNet. They will switch to the new secret at that time.
2. At least one day before, put the new secret in Vault as `partnernet/next`.
3. Restart callback-receiver (`kpctl restart callback-receiver`) so it loads both secrets. Check the logs show `signature: 2 secrets loaded`.
4. At the agreed time PartnerNet switches. Watch the KP-4012 rate: it should stay at zero.
5. The next day, move the new secret to `partnernet/current`, delete `next`, and restart callback-receiver again.

## Common mistake

Updating Vault but forgetting the restart. The pods keep the old secret in memory and every callback fails with KP-4012. This is exactly what happened in INC-001.
