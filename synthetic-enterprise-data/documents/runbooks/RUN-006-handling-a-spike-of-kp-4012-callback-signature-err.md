---
id: RUN-006
title: Handling a spike of KP-4012 callback signature errors
type: runbook
version: 2
updated: 2026-09-21
status: current
---

# Handling a spike of KP-4012 callback signature errors

## What the alert means

The alert CallbackSignatureErrors fires when more than 20 callbacks in 5 minutes are rejected with **KP-4012** (signature invalid). Each rejected callback is a top-up or withdrawal that will stay PENDING. PartnerNet retries only 3 times (after 30 seconds, 2 minutes and 10 minutes), so you have roughly 12 minutes before callbacks are lost for good.

Do not confuse this with KP-4021 (duplicate callback), which is harmless.

## Most common cause: the shared secret changed

PartnerNet signs each callback with a shared secret. If they rotate it and we still use the old one (or the other way round), every signature check fails. This caused INC-001.

## Steps

1. Check whether **all** callbacks fail or only some. All failing points to the secret. Only some failing points to something in the body (for example an encoding problem or a proxy changing the body).
2. Ask the PartnerNet operations desk whether they rotated the secret today. Their contact is in the on-call handbook.
3. Check which secret version callback-receiver loaded: `kpctl exec callback-receiver -- kp-secrets version partnernet`. Compare it with the latest version in Vault.
4. If Vault has the new secret but the pods have the old one, restart callback-receiver: `kpctl restart callback-receiver`. Services read secrets only at start-up.
5. If Vault has the old secret, follow RUN-007 to load the new one.

## After it is fixed

Callbacks that PartnerNet gave up on will not come back. Run the pending-sweeper (RUN-009) so those transactions get their final status.
