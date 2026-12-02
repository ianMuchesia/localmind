---
id: RUN-018
title: On-call handover checklist
type: runbook
version: 1
updated: 2026-01-20
status: current
---

# On-call handover checklist

At the start of every on-call week (Monday 09:00 EAT), the outgoing and incoming engineers go through this list together:

1. Open incidents and their status.
2. Alerts that fired in the last week and whether they were real.
3. Planned changes this week (deploys, PartnerNet secret rotation, maintenance windows).
4. Known problems with PartnerNet or SMSBridge.
5. Check that the incoming engineer can log in to `kpctl`, Grafana, Vault and the pager.
6. Check the pager test: the incoming engineer acknowledges a test page within 5 minutes.

Write the handover in the `#oncall` channel.
