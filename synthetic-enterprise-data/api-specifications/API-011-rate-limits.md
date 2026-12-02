---
id: API-011
title: Rate limits
type: api
version: 2
updated: 2026-03-16
status: current
---

# Rate limits

## Limits

- **300 requests per minute** per API key (merchants) or per user token (app).
- OTP resend: 3 per 15 minutes per phone number.

## When you go over

The api-gateway answers HTTP 429 with **KP-5003** and a `Retry-After` header (seconds to wait).

## Advice for merchants

Spread requests out, cache transaction lists, and use webhooks (API-013) instead of polling.

## Change history

Raised from 100 to 300 requests per minute on 16 March 2026.
