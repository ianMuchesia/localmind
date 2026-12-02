---
id: INC-003
title: OTP SMS delayed by up to 12 minutes
type: incident
version: 1
updated: 2026-02-03
status: current
---

# OTP SMS delayed by up to 12 minutes

**Severity:** SEV-2 · **Date:** 2026-02-03 · **Status:** closed

## Summary

SMSBridge had congestion on one mobile network. OTP messages arrived 8 to 12 minutes late, after the codes had already expired. New-device logins failed with KP-1003 (OTP expired).

## Impact

About 9,000 users could not log in on a new phone for 2 hours 10 minutes. KP-1003 errors were 40 times higher than normal.

## Timeline (EAT)

- 08:15 Median SMS delivery time rises above 2 minutes.
- 08:40 Support reports many "code not received" calls.
- 08:55 OtpSmsDelay alert fires. (The threshold was 5 minutes at the time.)
- 09:30 SMSBridge confirms congestion on their link to one mobile network.
- 10:25 SMSBridge fixes the link. Delivery returns to normal.

## Root cause

The direct cause was SMSBridge's congestion. Our part: we had only one SMS route, so we could not move OTP messages elsewhere, and the alert threshold was too high to warn us early.

## Fix

SMSBridge fixed their link. Some engineers suggested making codes valid for 15 minutes; the security team refused, because longer-lived codes are easier to misuse.

## Follow-up actions

- Add a backup SMS route that can be switched on with one command (done; RUN-010).
- Lower the OtpSmsDelay alert to 60 seconds median for 10 minutes (done).
- Keep the 5-minute OTP validity (decision recorded).
