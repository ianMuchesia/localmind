---
id: SUP-014
title: Customer received two SMS for one payment
type: support
version: 1
updated: 2026-03-26
status: current
---

# Customer received two SMS for one payment

## What the customer says

"I got two messages saying my top-up was successful. Was I charged twice?"

## What to check

Look at the transaction list in the support console. If there is only **one** transaction, the customer was charged once; only the message was duplicated.

## Why it can happen

PartnerNet sometimes sends the same callback twice. Normally the duplicate is rejected (KP-4021) and no second SMS is sent. In March 2026 a bug caused duplicate SMS (INC-007).

## If there really are two transactions

That is a different problem (a double payment). Escalate to level 2 immediately.
