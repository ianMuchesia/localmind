---
id: API-009
title: PartnerNet callback format
type: api
version: 3
updated: 2026-09-21
status: current
---

# PartnerNet callback format

## Who calls whom

PartnerNet calls **us** at `POST https://callbacks.kibokopay.example/partnernet`.

## Body

```json
{"partner_ref": "PN-77120391", "result": "succeeded", "amount": 2000,
 "timestamp": "2026-09-21T10:15:02Z", "metadata": {"channel": "ussd"}}
```

The `metadata` object can be large for merchant withdrawals (up to 12 KB).

## Signature

Header `X-PN-Signature` = HMAC-SHA256 of the raw body using the shared secret from Vault. A wrong signature returns HTTP 401 with **KP-4012**.

## Our answers

| Answer | When |
|---|---|
| HTTP 200 | accepted and queued |
| HTTP 200 + KP-4021 | duplicate, already processed |
| HTTP 401 + KP-4012 | signature invalid |
| HTTP 404 + KP-4013 | unknown transaction |
