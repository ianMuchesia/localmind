---
id: ARCH-008
title: Monitoring and alerts
type: architecture
version: 1
updated: 2026-04-11
status: current
---

# Monitoring and alerts

## Dashboards

Grafana has one dashboard per service, plus a "Payments health" overview showing:

- payments per minute, split by status (`SUCCESS`, `FAILED`, `PENDING`)
- number of transactions `PENDING` for more than 10 minutes
- callback errors by code (KP-4012, KP-4013, KP-4021)
- length of the `callbacks.incoming` queue
- p50 and p99 response time of the api-gateway

## Alerts that page the on-call engineer

| Alert | Fires when |
|---|---|
| PendingTooLong | more than 200 transactions PENDING for over 15 minutes |
| CallbackSignatureErrors | more than 20 KP-4012 errors in 5 minutes |
| CallbackQueueBacklog | `callbacks.incoming` longer than 1,000 messages for 5 minutes |
| GatewayErrorRate | more than 2% of api-gateway responses are 5xx for 5 minutes |
| DatabaseReplicationLag | replica more than 30 seconds behind |
| OtpSmsDelay | median SMS delivery time above 60 seconds for 10 minutes |

## Alerts that only create a ticket

- Duplicate callbacks (KP-4021) above 5% of all callbacks.
- Disk usage on the database above 75%.

## Known gap

Synthetic monitoring sends small test callbacks only. Large callbacks are not tested (see INC-004).
