---
id: DB-004
title: The otp_codes table
type: database
version: 2
updated: 2026-10-03
status: current
---

# The otp_codes table

## What it stores

One row per one-time code (OTP) sent by SMS: `user_id`, `code_hash`, `created_at`, `expires_at`, `attempts`, `used`.

## Rules

- `expires_at` is `created_at` + 5 minutes. After that, verification returns **KP-1003** (OTP expired).
- `attempts` counts wrong tries. At 3, the code is dead and the user must ask for a new one.
- Only the newest code of a user is valid. Asking for a new code makes older codes invalid; typing an old code gives **KP-1004**.
- Codes are stored as a hash, so support cannot see them.

## Cleanup

The nightly cleanup job deletes rows older than 7 days (DB-006). It must never delete codes that are less than 1 hour old (see INC-021).
