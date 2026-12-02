---
id: POL-003
title: Secrets handling policy
type: policy
version: 1
updated: 2026-02-01
status: current
---

# Secrets handling policy

## Rules

- All passwords, API keys, certificates and shared secrets are stored in **Vault**.
- Secrets are never written in code, documents, tickets, chat, emails or AI tools.
- Nobody, including engineers, may share the production database password with anyone. Services get credentials from Vault automatically.
- If a secret might have leaked, report it to security immediately; it will be rotated.

## Who can read production secrets

Only the services themselves and two named infrastructure engineers for emergencies. Every read is logged by Vault.
