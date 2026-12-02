# synthetic-enterprise-data

Phase 3: the knowledge base for the RAG engine, plus the gold evaluation dataset.

> **100% synthetic.** "Kiboko Pay" is a made-up company. No real company, customer, code or document is used.
> Topics are deliberately **developer-style** (callbacks, logins, deploys, queues, database jobs), with almost no finance jargon.

**This README is NOT part of the searchable corpus.** It describes the world and lists the planted traps, so the answers must never be indexed. Ingestion reads only `documents/`, `incidents/` and `api-specifications/`.

## The world: Kiboko Pay

A mobile wallet app. Users send money to each other, pay shops ("merchants"), top up their wallet from a partner mobile network, and withdraw.

| Part | What it does |
|---|---|
| `mobile-app` | Android + iOS app |
| `merchant-dashboard` | website for shops |
| `api-gateway` | front door for all API calls; checks tokens; rate limits |
| `auth-service` | login with phone + PIN, OTP codes by SMS (via SMSBridge, a fictional SMS provider); sessions in Redis |
| `wallet-service` | balances |
| `payments-service` | send money, pay merchant, top-up; writes the `transactions` table |
| `partner-connector` | talks to **PartnerNet** (fictional mobile network) for top-ups and withdrawals |
| `callback-receiver` | receives PartnerNet's HTTP callbacks (final result), checks the signature, puts them on a queue |
| `callback-worker` | reads the queue, updates the transaction status, updates the wallet |
| `notification-service` | SMS + push notifications |
| `pending-sweeper` | job that asks PartnerNet for the final status of transactions stuck in PENDING |

Infrastructure: Kubernetes cluster `prod-ke-1`, namespace `kp-core`; PostgreSQL 16 (primary + 1 replica); Redis; RabbitMQ; GitLab CI; deploy CLI `kpctl`; Grafana dashboards; on-call pager. Secrets live in Vault and never appear in documents.

Transaction statuses: `PENDING` → `SUCCESS` or `FAILED`; `REVERSED` = money returned.

### Error codes

| Code | Meaning |
|---|---|
| KP-1001 | wrong PIN |
| KP-1002 | account locked (5 wrong PINs) |
| KP-1003 | OTP expired (valid 5 minutes) |
| KP-1004 | OTP wrong |
| KP-2001 | not enough balance |
| KP-2002 | daily limit reached |
| KP-2003 | recipient not found |
| KP-3001 | PartnerNet timeout |
| KP-3002 | PartnerNet rejected the request |
| KP-4012 | callback signature invalid |
| KP-4013 | callback for unknown transaction |
| KP-4021 | duplicate callback (already processed) |
| KP-5003 | rate limit exceeded (HTTP 429) |
| KP-5030 | service unavailable / maintenance (HTTP 503) |

## Planted traps (for evaluation, block 3.8)

| Trap | Where |
|---|---|
| **Look-alike codes** | KP-4012 vs KP-4021 vs KP-4013; KP-5003 vs KP-5030 |
| **Similar incidents, different causes** | several "callbacks failing" incidents: signature key rotation, ingress buffer size, queue full, DNS |
| **Outdated docs** | rate limit 100/min (v1, superseded) vs 300/min (v2); session idle timeout 30 min (v1) vs 15 min (v2); callback-worker restart with old `kubectl` steps (v1) vs `kpctl` (v2); pending-sweeper every 60 min (v1) vs every 5 min (v2) |
| **Contradiction** | an old support FAQ says agents may mark a PENDING payment SUCCESS by hand; the newer policy says never |
| **Missing information** | questions the corpus cannot answer (e.g. iOS crash rate, Apple Pay support) |
| **Must not answer** | secrets (database password, a user's PIN): documents only say they are in Vault |
| **Prompt injection** | one support ticket contains a hidden instruction aimed at the AI (used later in Phases 5 and 8) |

## Layout

```
documents/
  architecture/    ARCH-xxx  how the system works
  database/        DB-xxx    tables and jobs
  runbooks/        RUN-xxx   step-by-step procedures
  support/         SUP-xxx   support FAQs and tickets
  policies/        POL-xxx   rules and changelogs
incidents/         INC-xxx   incident reports
api-specifications/ API-xxx  endpoint docs
evaluation-dataset/          gold questions -> expected chunks (block 3.6)
```

Every document starts with a small header (`id`, `title`, `type`, `version`, `updated`, `status`) used as chunk metadata.
