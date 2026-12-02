---
id: SUP-005
title: Customer says the app shows daily limit reached
type: support
version: 2
updated: 2026-04-02
status: current
---

# Customer says the app shows daily limit reached

## What the customer sees

Error **KP-2002** when sending money or paying a merchant.

## Explanation

Every user has a maximum amount they can send per day. The counter resets at **midnight East Africa Time**. Top-ups do not count towards the limit.

## What to do

- Check the user's `daily_sent` in the support console.
- If the user has not reached the limit but still gets KP-2002, escalate: it may be a bug like INC-008.
- Support cannot raise the limit. Requests for a higher limit go to the compliance team by email.
