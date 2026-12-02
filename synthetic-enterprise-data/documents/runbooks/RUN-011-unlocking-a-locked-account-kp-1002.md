---
id: RUN-011
title: Unlocking a locked account (KP-1002)
type: runbook
version: 2
updated: 2026-07-01
status: current
---

# Unlocking a locked account (KP-1002)

## Background

After 5 wrong PINs in a row, auth-service locks the account (**KP-1002**). The user cannot log in until support unlocks it. This protects users whose phone was stolen.

## Steps (support level 2 only)

1. Verify the caller's identity with the standard questions: full name, ID number, date of birth, and the amount of their last successful transaction.
2. **Never** ask for the PIN or the OTP code. Support never needs them (SUP-015).
3. In the support console, open the user, choose "Unlock account" and enter the ticket number. This resets `failed_pin_count` and `locked` and writes an `audit_log` entry.
4. Tell the user to log in and, if they forgot the PIN, to use "Forgot PIN" in the app.

## If many accounts lock at the same time

That is not a user problem; it is probably a bug (see INC-016). Escalate to engineering instead of unlocking accounts one by one.
