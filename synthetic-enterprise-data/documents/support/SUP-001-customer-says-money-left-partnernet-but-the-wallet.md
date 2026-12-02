---
id: SUP-001
title: Customer says money left PartnerNet but the wallet was not topped up
type: support
version: 3
updated: 2026-07-09
status: current
---

# Customer says money left PartnerNet but the wallet was not topped up

## What the customer says

"I topped up 2,000. PartnerNet sent me an SMS that the money was taken, but my Kiboko Pay balance did not change."

## What is usually happening

The top-up is `PENDING`. PartnerNet took the money, but its callback has not reached us yet, or it was delayed (ARCH-003). This is the most common support call.

## What to do

1. Find the transaction in the support console using the phone number. Check its status and age.
2. **PENDING, less than 10 minutes old:** ask the customer to wait. Most top-ups finish within minutes.
3. **PENDING, more than 10 minutes old:** the pending-sweeper checks it every 5 minutes. Tell the customer it will be settled automatically and they will get an SMS. Check the "Payments health" dashboard for an ongoing incident.
4. **PENDING, more than 30 minutes old:** escalate to level 2 with the transaction ID (SUP-013).
5. **FAILED or REVERSED:** PartnerNet returns the money to the customer's PartnerNet account, usually within 24 hours.

## Never

- Never change the transaction status yourself (POL-002).
- Never promise a time you cannot control. Say "it will be settled automatically and you will receive an SMS".
