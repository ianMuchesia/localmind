---
id: ARCH-002
title: How a send-money payment flows
type: architecture
version: 2
updated: 2026-06-18
status: current
---

# How a send-money payment flows

## The short version

When Amina sends money to Brian, both of them are Kiboko Pay users, so the money never leaves our system. It is a move between two balances inside wallet-service.

## Step by step

1. The app calls `POST /v2/payments/send` on the api-gateway with the recipient's phone number and the amount.
2. The api-gateway checks the access token and the rate limit, then forwards the request to payments-service.
3. payments-service checks that the recipient exists. If not, it returns **KP-2003** (recipient not found).
4. payments-service asks wallet-service to move the amount. wallet-service checks the balance (**KP-2001** if too low) and the daily limit (**KP-2002** if reached).
5. If everything is fine, wallet-service moves the money in one database transaction and payments-service saves the transaction with status `SUCCESS`.
6. payments-service puts a message on the `notifications` queue. notification-service sends an SMS and a push message to both users.

## Why send-money is never PENDING

Because both balances live in our own database, the move happens in one step. A send-money payment is either `SUCCESS` or `FAILED` within about one second.

Only payments that involve PartnerNet (top-ups and withdrawals) can be `PENDING`, because we must wait for PartnerNet's answer. See ARCH-003.

## Typical timings

- Median end-to-end time: about 250 ms.
- 99th percentile: about 900 ms.
