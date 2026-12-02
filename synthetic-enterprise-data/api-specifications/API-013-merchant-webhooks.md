---
id: API-013
title: Merchant webhooks
type: api
version: 1
updated: 2026-06-18
status: current
---

# Merchant webhooks

## What a merchant webhook is

When a customer pays a merchant, **we** call the merchant's own URL to tell them. This is a merchant webhook. It is not the same as a PartnerNet callback (which PartnerNet sends to us).

## Body we send

```json
{"event": "payment.succeeded", "transaction_id": "tx_...", "amount": 820, "merchant_code": "SHOP4821"}
```

Signed with header `X-KP-Signature` using the merchant's own secret.

## Retries

If the merchant does not answer HTTP 200, we retry 5 times over 1 hour. Failed webhooks are listed in the merchant-dashboard under "Undelivered events".
