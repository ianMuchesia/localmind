---
id: ARCH-001
title: Kiboko Pay system overview
type: architecture
version: 3
updated: 2026-08-02
status: current
---

# Kiboko Pay system overview

## What Kiboko Pay does

Kiboko Pay is a mobile wallet. Users can send money to other users, pay shops (we call them merchants), top up their wallet from PartnerNet (our partner mobile network), and withdraw money back to PartnerNet.

## The main services

All services run in the Kubernetes cluster `prod-ke-1`, namespace `kp-core`.

- **api-gateway**: every request from the app or a merchant passes through here first. It checks the access token and applies rate limits.
- **auth-service**: login with phone number and PIN, and one-time codes (OTP) sent by SMS.
- **payments-service**: creates transactions (send money, pay merchant, top-up, withdraw) and saves them in the `transactions` table.
- **wallet-service**: keeps every user's balance.
- **partner-connector**: the only service that talks to PartnerNet.
- **callback-receiver** and **callback-worker**: receive and process the final result that PartnerNet sends back for top-ups and withdrawals.
- **notification-service**: sends SMS and push notifications.
- **pending-sweeper**: a job that checks transactions that have been stuck in PENDING for too long.

## Shared building blocks

- PostgreSQL 16 database (one primary, one read replica).
- Redis for login sessions and short-lived data.
- RabbitMQ queues between services.
- Grafana for dashboards; alerts go to the on-call pager.

## Where to read more

The payment flow is described in ARCH-002, top-ups and callbacks in ARCH-003 and ARCH-004, login in ARCH-005.
