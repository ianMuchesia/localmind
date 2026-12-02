---
id: API-014
title: Idempotency keys
type: api
version: 2
updated: 2026-11-05
status: current
---

# Idempotency keys

## The problem

On a bad network, the app may send the same payment request twice (the first answer got lost). Without protection, the user pays twice.

## The rule

Every `POST` that moves money must include the header `Idempotency-Key` with a unique value (a UUID). If we receive the same key again within 24 hours, we return the first result instead of making a new payment.

## Errors

Missing key on `/v2/payments/*`: HTTP 400. Same key with a different body: HTTP 409.

Made mandatory in November 2026 after INC-023.
