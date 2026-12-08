# Agent-Brain (legacy shared map + fence business API)

Created for Conor Gomes / Autonomous-Agentic-Workflows.

## Memory source of truth

**Moved.** The unified agent memory is Origin `conor-gomes/agent-brain`. See [SOURCE_OF_TRUTH.md](SOURCE_OF_TRUTH.md).

The `context/` tree here (`shared-context.json`, `contextmap.py`, `wiki/`) is a **legacy snapshot** from Aug 2026. Adapter snippets under `context/adapters/` are retired and point at Origin. Ingest the snapshot from the Origin checkout with `consolidate` (absolute path to this repo's `context/`); do not treat the JSON here as live SoT.

## What still lives here

- Fence / 208 F&G business engine pieces (`main.py`, Stripe webhook helpers, audit services)
- Docs under `docs/` for webhook setup (no secret values)

## Unified brain contract

Agent-Brain is the integration boundary for neural execution, orchestration, context
maps, and durable audit storage:

- `POST /api/v1/brain/events` validates and ingests a typed event, deduplicates it by
  `dedupe_key`, appends it to a durable local log, computes a SHA-256 chain hash, and
  records an audit row in BigQuery when ADC is available.
- `GET /api/v1/brain/context` exposes the deduplicated context view with optional
  `source`, `owner`, and `event_type` filters.
- `GET /api/v1/brain/context/{event_id}` retrieves one record.
- `GET /api/v1/brain/status` and `GET /status` report model, source, and storage state.
- `GET /events/stream` streams accepted records as server-sent events.

Every event carries `observed_at`, `owner`, `source_type`, `confidence`, `staleable`,
provenance, a `trace_id`, and a stable semantic `dedupe_key`. Fields for secrets,
tokens, private keys, mnemonics, passwords, and related credentials are rejected.
Historical screenshot observations live in `context/unified-brain-seed.json`; they
remain explicitly stale-able and do not prove current deployment or authentication.

Configuration is opt-in through the `BRAIN_*` variables documented in `.env.example`.
BigQuery remains an audit sink, while the local append-only log is the default durable
fallback for development and Cloud Run deployments with writable `/tmp`.

## Unified workflow hub (this repo)

The cross-provider agentic workflow is coordinated from this repository:

- `workflow/manifest.json` — provider, repository, device, and agent registry
- `workflow/UNIFIED_WORKFLOW.md` — the fleet operating contract (agent message bus, shared
  progress, production gate)
- `workflow/progress.json` + `workflow/snapshots/` — fleet task states; merge with
  `python workflow/sync_shared_context.py merge`
- `.github/workflows/workflow-sync-check.yml` — production-gate CI (schema + snapshots +
  conflict-marker scan)
- `site/index.html` — the Autonomous Agentic Lab website (live at
  autonomous-agentic-lab.leaflesspine5.chatgpt.site)
- `docs/FUNDING_PARTNERSHIP.md` — funding and partnership brief

Detailed audit, recovery, and production-push deliverables live in the private
`Autonomous-Agentic-Workflows/local-recovery` workspace (pointer list in
`workflow/audit-links.md`).

## Safety

Do not commit recovery mnemonics, WIF keys, or live API secrets. Wallet recovery material belongs outside git (Linear ORC-20 / ORC-22).

## Stripe webhook receiver

The Fence Tool webhook service lives in `services/stripe_webhook_receiver.py` (separate process from `main:app`). It **fails closed** without `STRIPE_WEBHOOK_SECRET` (see [docs/stripe-webhook-setup.md](docs/stripe-webhook-setup.md)).

Copy [.env.example](.env.example) for required environment variables. Run tests:

```bash
pip install -r requirements.txt
python -m pytest tests/test_stripe_webhook.py -v
```
