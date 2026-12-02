---
id: ARCH-003
title: How a top-up from PartnerNet flows
type: architecture
version: 2
updated: 2026-07-09
status: current
---

# How a top-up from PartnerNet flows

## The short version

A top-up moves money from the user's PartnerNet mobile account into their Kiboko Pay wallet. We cannot finish it alone: we ask PartnerNet, and PartnerNet tells us the result later. Until then the transaction is `PENDING`.

## Step by step

1. The app calls `POST /v2/topups` with the amount.
2. payments-service saves a transaction with status `PENDING`.
3. partner-connector sends the request to PartnerNet. PartnerNet answers "accepted" within a few seconds. If PartnerNet does not answer in 10 seconds, the transaction becomes `FAILED` with **KP-3001** (PartnerNet timeout). If PartnerNet says no, it becomes `FAILED` with **KP-3002**.
4. PartnerNet asks the user to confirm on their phone (a pop-up where they type their PartnerNet PIN).
5. When the user confirms, PartnerNet sends us a **callback**: an HTTP request to our callback-receiver with the final result.
6. callback-worker processes the callback: it sets the transaction to `SUCCESS` (and adds the money to the wallet) or `FAILED`.

## Why top-ups can stay PENDING

- The user never confirms the pop-up on their phone.
- PartnerNet's callback never reaches us (network problems, our callback-receiver is down, the callback is rejected).
- The callback arrives but fails to process.

For transactions that stay PENDING too long, the pending-sweeper job asks PartnerNet directly for the final status (see ARCH-006).

## Withdrawals

Withdrawals work the same way in the other direction: money leaves the wallet first (held), and is returned (`REVERSED`) if PartnerNet reports a failure.
