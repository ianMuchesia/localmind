---
id: POL-004
title: Incident severity levels
type: policy
version: 1
updated: 2026-01-05
status: current
---

# Incident severity levels

| Level | Meaning | Example | Response |
|---|---|---|---|
| SEV-1 | most users cannot pay, or money could be lost | all callbacks failing, database down | page immediately, all hands, report in 3 days |
| SEV-2 | a main feature broken for many users | top-ups delayed for an hour | page on-call, report in 3 days |
| SEV-3 | partial problem, workaround exists | slow history screen | ticket, short note |
| SEV-4 | cosmetic | wrong text in the app | ticket |

The severity can be raised or lowered during the incident. When unsure, choose the higher level.
