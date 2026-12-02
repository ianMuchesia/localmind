---
id: ARCH-007
title: Infrastructure - Kubernetes, database, Redis and RabbitMQ
type: architecture
version: 2
updated: 2026-08-15
status: current
---

# Infrastructure

## Kubernetes

- Production cluster: `prod-ke-1`. Staging cluster: `stage-ke-1`.
- All Kiboko Pay services run in namespace `kp-core`.
- Each service has at least 2 replicas, except pending-sweeper (a CronJob).
- We deploy with our own CLI tool `kpctl`, which wraps Helm and adds safety checks (see RUN-001).

## Ingress

All outside traffic (app, merchants, PartnerNet callbacks) enters through the ingress proxy. The proxy limits request headers to 16 KB. The setting lives in the `ingress-config` Helm values.

## PostgreSQL

- Version 16, one primary and one read replica.
- Services write only to the primary. Reports and the merchant-dashboard read from the replica.
- Replication lag is normally under 1 second. An alert fires when it is above 30 seconds.
- Backups run every night at 01:00 EAT.

## Redis

Used for login sessions, OTP rate limits and short-lived caches. If Redis restarts, users are logged out but no money data is lost.

## RabbitMQ

Main queues: `callbacks.incoming`, `notifications`, `payments.events`. Each queue has a dead-letter queue (for example `callbacks.incoming.dlq`) where messages go after 5 failed processing attempts.

## Secrets

Passwords, API keys and the PartnerNet shared secret are stored in Vault. They are never written in documents, tickets or chat. Services read them at start-up.
