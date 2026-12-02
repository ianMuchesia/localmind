---
id: ARCH-006
title: The pending-sweeper job
type: architecture
version: 2
updated: 2026-07-09
status: current
---

# The pending-sweeper job

## Why it exists

Sometimes PartnerNet's callback never reaches us, for example when our callback-receiver was down for longer than PartnerNet's retries. Without help, those transactions would stay `PENDING` forever and the user would not get their money.

## What it does

The pending-sweeper is a Kubernetes CronJob in namespace `kp-core`.

- It runs **every 5 minutes**.
- It selects transactions that have been `PENDING` for more than **10 minutes**.
- For each one, partner-connector asks PartnerNet: "what is the final status of transaction X?"
- If PartnerNet says succeeded or failed, the sweeper updates the transaction exactly as a callback would (through the same code in callback-worker).
- If PartnerNet says "still waiting for the user", the sweeper leaves it and tries again next time.
- After **24 hours** still PENDING, the transaction is marked `FAILED` and money that was held is returned (`REVERSED`).

## Limits

- At most 500 transactions per run, to avoid flooding PartnerNet.
- If PartnerNet's status API is down, the sweeper logs `sweeper: partner status unavailable` and retries on the next run.

## History

Before July 2026 the sweeper ran once an hour and only picked transactions older than 30 minutes. We changed it to every 5 minutes after INC-009, where users waited too long for their money.
