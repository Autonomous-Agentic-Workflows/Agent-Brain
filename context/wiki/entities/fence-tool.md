---
title: The Fence Tool (208 F&G Estimator)
created: 2026-08-21T22:10:12Z
updated: 2026-08-21T22:10:12Z
type: entity
tags: ["finance", "business", "tools"]
sources:
  - shared-context.json:projects.fence-tool
  - contextmap.py
confidence: medium
contested: false
contradictions: []
---
# The Fence Tool (208 F&G Estimator)

**Slug:** `fence-tool`
**Status:** active
**Root:** `C:\Users\jayla\Agent-Brain`
**Owners:** conor-ops

## Summary

FastAPI quote engine + Stripe invoicing for 208 Fence and Gate. Live Stripe acct acct_1SaLhrK0SmOAVeBS.

## Completed

- Quote engine with material/gate rates
- Lead logging to leads.jsonl
- Stripe live: first revenue $217 GMV, $21.70 take (10%)
- ReflexBus NEW_FENCE_LEAD hook on :18889
- Enterprise Cloud Run deploy: https://enterprise-app-464046919021.us-central1.run.app (HTTP 200)
- Stripe webhook receiver on :18892 (BETA/dev mode, sig verify, 6/6 tests)
- Stripe webhook receiver live in BETA: services/stripe_webhook_receiver.py on :18892, 6/6 pytest, smoke events logged to data/stripe_events.jsonl, dev-mode + signed modes, blocks sk_live at startup

## Next

- Serve estimator UI from app (out of Downloads)
- Stripe webhooks to :18892
- Leads -> BigQuery
- Quote PDF/email path
- Wire Stripe webhooks to :18892

## Links

Related entities: [[agent-brain]] [[reflexbus]]

## External links

- **gcp**: `gen-lang-client-0999709111`
- **service**: `enterprise-app-464046919021.us-central1.run.app`
- **webhook**: `localhost:18892`
