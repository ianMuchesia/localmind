---
id: API-001
title: Authentication and access tokens
type: api
version: 2
updated: 2026-05-30
status: current
---

# Authentication and access tokens

## Getting a token

`POST /v2/auth/login` with body `{"phone": "+2547...", "pin": "1234"}`.

Success returns `{"access_token": "...", "expires_in": 3600}`. The token is valid for **60 minutes**.

## Using the token

Send it on every call in the header `Authorization: Bearer <token>`. Without a valid token the api-gateway answers HTTP 401.

## Errors

| Code | Meaning |
|---|---|
| KP-1001 | wrong PIN |
| KP-1002 | account locked after 5 wrong PINs |

## New devices

If the phone is new, login returns `{"otp_required": true}` and the app must call `/v2/auth/otp/verify` (API-002).
