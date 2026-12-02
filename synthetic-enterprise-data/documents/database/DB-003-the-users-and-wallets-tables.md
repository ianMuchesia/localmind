---
id: DB-003
title: The users and wallets tables
type: database
version: 2
updated: 2026-03-14
status: current
---

# The users and wallets tables

## users

One row per person: `id`, `phone`, `name`, `pin_hash`, `failed_pin_count`, `locked` (true/false), `created_at`.

- The PIN is never stored, only a hash of it (`pin_hash`). Nobody can read a user's PIN, not even engineers.
- `failed_pin_count` goes up with every wrong PIN and resets after a correct login. At 5 the account is locked (**KP-1002**).

## wallets

One row per user: `user_id`, `balance`, `held`, `daily_sent`, `daily_reset_at`.

- `balance` is the money the user can spend.
- `held` is money reserved for a withdrawal that is still PENDING.
- `daily_sent` counts how much was sent today. When it reaches the daily limit, payments fail with **KP-2002**. It resets at midnight East Africa Time.

## Who may write

Only wallet-service writes to `wallets`. Only auth-service writes the PIN fields of `users`.
