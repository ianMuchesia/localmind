---
id: DB-006
title: The nightly cleanup job
type: database
version: 2
updated: 2026-10-03
status: current
---

# The nightly cleanup job

## What it does

A Kubernetes CronJob `db-cleanup` in namespace `kp-core`. It runs every night at **02:00 EAT**.

1. Deletes rows in `otp_codes` older than **7 days**.
2. Moves rows in `callbacks` older than **90 days** to `callbacks_archive`.
3. Deletes expired sessions that Redis could not clean (rare).

## Safety rule added after INC-021

The job checks `created_at < now() - interval '7 days'` and refuses to run if the calculated cut-off is less than 1 hour in the past. Before October 2026 a timezone bug made it delete fresh OTP codes.

## How to check it ran

Look at the CronJob history: `kpctl jobs history db-cleanup`. A successful run ends with the log line `cleanup: done`.
