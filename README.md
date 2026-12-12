# Agent-Brain (legacy shared map + fence business API + unified brain API)

Created for Conor Gomes / Autonomous-Agentic-Workflows.

## Memory source of truth

**Moved.** The unified agent memory is Origin `conor-gomes/agent-brain`. See [SOURCE_OF_TRUTH.md](SOURCE_OF_TRUTH.md).

The `context/` tree here (`shared-context.json`, `contextmap.py`, `wiki/`) is a **legacy snapshot** from Aug 2026. Adapter snippets under `context/adapters/` are retired and point at Origin. Ingest the snapshot from the Origin checkout with `consolidate` (absolute path to this repo's `context/`); do not treat the JSON here as live SoT.

## What still lives here

A FastAPI service (`main.py`, app version 3.0.0) for **208 Fence and Gate** with two parts:

- **Fence business engine:** health check, a fence-quote endpoint, optional lead logging to a local file, and an optional alert POST to a local OpenClaw-style event URL.
- **Unified brain API** (added in PR #9): typed event ingestion, a deduplicated context view, status, and a server-sent event stream. See [Unified brain contract](#unified-brain-contract).

Supporting modules cover audit records (`services/audit_service.py`), the Stripe webhook receiver (`services/stripe_webhook_receiver.py`, run as a separate process), and the legacy context map. Docs under `docs/` cover the HTTP API, deployment, and webhook setup (no secret values).

## Quick start

Python 3.12 (the Dockerfile and deploy guide use 3.12).

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # uncomment only the names you need
uvicorn main:app --reload --host 127.0.0.1 --port 8080 --env-file .env
```

Then open `http://127.0.0.1:8080/health` or the interactive docs at `http://127.0.0.1:8080/docs`.

Docker (the image starts uvicorn against `main:app` on `0.0.0.0:8080`; prefer localhost port mapping on a workstation):

```bash
docker build -t agent-brain .
docker run --rm -p 127.0.0.1:8080:8080 --env-file .env agent-brain
```

`Procfile` (added in PR #6) defines two process types for Heroku-style platforms: `web` (`main:app` on `$PORT`, default 8080) and `webhook` (`services.stripe_webhook_receiver:app` on port 18892). Both bind `0.0.0.0`. Cloud Run uses the Dockerfile instead. Full deploy steps, including running the webhook as its own service, are in [docs/deploy.md](docs/deploy.md).

## Configuration

Copy `.env.example` and uncomment only what you need. Do not commit values, and do not rely on hardcoded fallback defaults in `main.py`; set every name you use explicitly in shared or deployed environments.

| Name | Purpose |
| --- | --- |
| `PORT` | Listen port for the Docker / Procfile entrypoint. Defaults to `8080`. Cloud Run injects it; do not set it there. |
| `STRIPE_ACCOUNT_ID` | Stripe account identifier echoed in `GET /` and quote responses. |
| `OPENCLAW_URL` | Base URL for the optional lead-alert POST (`/events` is appended). |
| `TELEGRAM_CHAT_ID` | Chat id included in the optional alert payload. |
| `LEADS_LOG_PATH` | JSONL lead log written after a quote. Leave it unset unless you point it at a durable, writable path. |
| `STRIPE_WEBHOOK_SECRET`, `STRIPE_API_KEY`, `STRIPE_WEBHOOK_PORT`, `STRIPE_EVENTS_LOG` | Stripe webhook receiver (separate process, port `18892` by default). Use test keys locally. See [docs/stripe-webhook-setup.md](docs/stripe-webhook-setup.md). |
| `GOOGLE_CLOUD_PROJECT` | Optional BigQuery audit sink (needs Application Default Credentials). |
| `BRAIN_CONTEXT_LOG_PATH` | Append-only brain event log. Defaults to `<system temp dir>/agent-brain/context-events.jsonl`. |
| `BRAIN_SEED_PATH` | Seed observations. Defaults to `context/unified-brain-seed.json`. |
| `BRAIN_ACTIVE_MODELS` | Comma-separated model names reported by the status endpoints. |
| `BRAIN_EMIT_BUS_UPDATES` | `true` / `1` / `yes` enables bus update emission. Off by default. |

The Stripe webhook receiver's behavior when `STRIPE_WEBHOOK_SECRET` is missing is changing in open PR #8 (ORC-93, fail closed). Check `services/stripe_webhook_receiver.py` on `main` for the current behavior.

## Unified brain contract

Agent-Brain is the integration boundary for neural execution, orchestration, context maps, and durable audit storage:

- `POST /api/v1/brain/events` validates and ingests a typed event, deduplicates it by `dedupe_key`, appends it to a durable local log, computes a SHA-256 chain hash, and records an audit row in BigQuery when ADC is available. Returns `503` if no storage is available.
- `GET /api/v1/brain/context` exposes the deduplicated context view with optional `source`, `owner`, and `event_type` filters.
- `GET /api/v1/brain/context/{event_id}` retrieves one record (`404` if unknown).
- `GET /api/v1/brain/status` and `GET /status` report model, source, and storage state.
- `GET /events/stream` streams accepted records as server-sent events.

Every event carries `observed_at`, `owner`, `source_type`, `confidence`, `staleable`, provenance, a `trace_id`, and a stable semantic `dedupe_key`. Fields for secrets, tokens, private keys, mnemonics, passwords, and related credentials are rejected. Historical screenshot observations live in `context/unified-brain-seed.json`; they remain explicitly stale-able and do not prove current deployment or authentication.

These routes have no authentication in `main.py`. Run the service on localhost or behind an authenticated proxy (the Cloud Run example in `docs/deploy.md` uses `--no-allow-unauthenticated`).

BigQuery remains an audit sink, while the local append-only log is the default durable fallback for development and Cloud Run deployments with writable `/tmp`.

## Usage

The full API is documented in [docs/api.md](docs/api.md). A minimal local call:

```bash
curl -s http://127.0.0.1:8080/health

curl -s -X POST http://127.0.0.1:8080/quote/fence \
  -H 'Content-Type: application/json' \
  -d '{"linear_feet": 100, "fence_type": "cedar_privacy", "walk_gates": 1, "drive_gates": 0}'

curl -s http://127.0.0.1:8080/api/v1/brain/status
```

Supported `fence_type` values in `main.py` are `cedar_privacy`, `cedar_good_neighbor`, `chain_link`, `vinyl_privacy`, and `ornamental_iron`.

## Unified workflow hub (this repo)

The cross-provider agentic workflow is coordinated from this repository:

- `workflow/manifest.json`: provider, repository, device, and agent registry
- `workflow/UNIFIED_WORKFLOW.md`: the fleet operating contract (agent message bus, shared progress, production gate)
- `workflow/progress.json` + `workflow/snapshots/`: fleet task states; merge with `python workflow/sync_shared_context.py merge`
- `.github/workflows/workflow-sync-check.yml`: production-gate CI (schema + snapshots + conflict-marker scan)
- `site/index.html`: the Autonomous Agentic Lab website
- `docs/FUNDING_PARTNERSHIP.md`: funding and partnership brief

Detailed audit, recovery, and production-push deliverables live in the private `Autonomous-Agentic-Workflows/local-recovery` workspace (pointer list in `workflow/audit-links.md`).

## Project layout

```
main.py                         FastAPI app: fence quote + unified brain routes
requirements.txt                Python dependencies (includes stripe)
Dockerfile                      Python 3.12 image, port 8080
Procfile                        web + webhook process types
.env.example                    Environment variable names (no values)
services/                       Audit, brain service/models, Stripe webhook receiver, Kepler watch helper
context/                        Legacy shared context snapshot + unified-brain seed (SoT is Origin; see above)
workflow/                       Fleet workflow registry, progress, sync script
docs/                           API, deploy, webhook setup, and project notes
site/                           Static lab website
tests/                          pytest modules for audit, brain, context map, and webhook
```

## Contributing and testing

```bash
pip install -r requirements.txt pytest
python -m pytest tests/
```

`stripe` is now in `requirements.txt` (PR #2). The `pytest` GitHub workflow (PR #3) runs the suite on pull requests. The commands were not re-run while writing this README (unverified).

Open a pull request against `main`. Do not commit API keys, webhook secrets, account identifiers, or personal file paths. Do not commit `__pycache__`, log files, or machine-specific data files (`.gitignore` covers the common ones).

## Safety

Do not commit recovery mnemonics, WIF keys, or live API secrets. Wallet recovery material belongs outside git (Linear ORC-20 / ORC-22).

## Stripe webhook receiver

The Fence Tool webhook service lives in `services/stripe_webhook_receiver.py` (separate process from `main:app`). It **fails closed** without `STRIPE_WEBHOOK_SECRET` (see [docs/stripe-webhook-setup.md](docs/stripe-webhook-setup.md)).

Copy [.env.example](.env.example) for required environment variables. Run tests:

```bash
pip install -r requirements.txt
python -m pytest tests/test_stripe_webhook.py -v
```
