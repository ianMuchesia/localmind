---
id: RUN-001
title: Deploying a service with kpctl
type: runbook
version: 3
updated: 2026-08-20
status: current
---

# Deploying a service with kpctl

## When to use this

Use this runbook for every production deployment of a Kiboko Pay service. Since August 2026 all deployments go through `kpctl`; plain `helm upgrade` or `kubectl apply` against `prod-ke-1` is not allowed.

## Before you start

- The merge request is approved by one other engineer and CI is green.
- The change is not inside a change freeze. Deploys on Friday after 15:00 EAT and on public holidays need approval from the head of engineering (POL-001).
- Check the "Payments health" dashboard. Do not deploy while an alert is firing unless the deploy is the fix.
- Tell the team in the `#deploys` channel: service name, version, and what changes.

## Steps

1. Log in: `kpctl login --cluster prod-ke-1`.
2. Look at what will change: `kpctl diff payments-service --version 4.18.3`. Read the output. If you see changes you did not expect (for example ingress settings or resource limits), stop and ask.
3. Deploy: `kpctl deploy payments-service --version 4.18.3`.
   - kpctl runs database migrations first (DB-009). If a migration fails, the deploy stops and nothing else changes.
   - Then it replaces pods one at a time (rolling update). At least one old pod keeps serving traffic until a new one is healthy.
4. Watch: `kpctl status payments-service` until all pods show `Ready`. This usually takes 2 to 4 minutes.

## After the deploy

- Watch the service dashboard for 15 minutes: error rate, p99 response time, and for payment services the PENDING count.
- For callback-receiver or callback-worker, also watch the KP-4012 rate and the `callbacks.incoming` queue length.
- Post "done" in `#deploys`.

## If something looks wrong

Do not try to fix forward under pressure. Roll back first (RUN-002), then investigate.
