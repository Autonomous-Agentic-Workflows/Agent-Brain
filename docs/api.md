# Agent-Brain API

Defined in `main.py`. Interactive docs are served by FastAPI at `/docs` and `/redoc` when the app is running.

The app title in code is "208 Fence and Gate — Autonomous Business Engine", version 3.0.0. None of these routes require authentication in `main.py`; keep the service on localhost or behind an authenticated proxy.

## `GET /`

Service status JSON: business name, service name, a status flag, the configured Stripe account id field, and the list of supported fence material keys. Keep responses off shared logs if the account id is sensitive in your environment.

## `GET /health`

Liveness check. Returns `{"status": "healthy", "uptime": "active"}`.

## `POST /quote/fence`

Creates an in-memory fence quote (it does not call Stripe in this handler). Request body (`QuoteRequest`):

| Field | Type | Notes |
| --- | --- | --- |
| `linear_feet` | number, required, > 0 | Total length to price |
| `fence_type` | string | One of `cedar_privacy` (default), `cedar_good_neighbor`, `chain_link`, `vinyl_privacy`, `ornamental_iron`. Unknown values are priced as `cedar_privacy`. |
| `walk_gates` | integer, >= 0 | Default 1 |
| `drive_gates` | integer, >= 0 | Default 0 |
| `customer_name` | string, optional | |
| `customer_email` | string, optional | |
| `customer_phone` | string, optional | |
| `property_address` | string, optional | |
| `include_tearout` | boolean | If true, adds a per-foot tear-out line |

The response includes project specs, a subtotal, a 50% deposit figure, and a placeholder Stripe checkout object. After the response is built, the app tries to append the record to `LEADS_LOG_PATH` and to POST a short alert to `{OPENCLAW_URL}/events` as background tasks. Those side effects fail silently if the file or URL is unavailable.

Rates and gate prices are constants in `main.py`.

## Unified brain routes

Added in PR #9. Models live in `services/brain_models.py`; storage and dedupe logic in `services/brain_service.py`.

| Route | Purpose |
| --- | --- |
| `POST /api/v1/brain/events` | Ingest one typed `BrainEvent`. Returns `{"accepted": true, "duplicate": <bool>, "record": {...}}`. Events with the same `dedupe_key` are reported as duplicates. Returns `503` if no storage is available. Credential-like fields are rejected by validation. |
| `GET /api/v1/brain/context` | Deduplicated records as `{"count": n, "records": [...]}`. Optional query filters: `source`, `owner`, `event_type`. |
| `GET /api/v1/brain/context/{event_id}` | One record, or `404`. |
| `GET /api/v1/brain/status`, `GET /status` | `healthy` or `degraded`, record count, `active_models` (from `BRAIN_ACTIVE_MODELS`), connected sources, and storage details. |
| `GET /events/stream` | Server-sent events (`text/event-stream`) for newly accepted records. |

Storage: an append-only JSONL log at `BRAIN_CONTEXT_LOG_PATH` (default under the system temp dir), seeded from `BRAIN_SEED_PATH` (default `context/unified-brain-seed.json`), with BigQuery audit rows when Application Default Credentials are available.

For the full event schema, see the OpenAPI docs at `/docs` or `services/brain_models.py`.

## Other services

These are separate modules, not routes on `main:app` unless you start them on their own:

- `services/audit_service.py`: audit records and Merkle-style hashing used by `tests/test_audit_service.py` and the brain service.
- `services/stripe_webhook_receiver.py`: Stripe webhook receiver, run as its own process (`Procfile` `webhook` entry, or the separate Cloud Run service in [deploy.md](deploy.md)). See [stripe-webhook-setup.md](stripe-webhook-setup.md).
- `services/kepler_watch.py`: helper used by the broader 208 Fence tooling.
- `context/contextmap.py`: legacy shared context map in this repo; canonical memory lives in Origin `conor-gomes/agent-brain` ([SOURCE_OF_TRUTH.md](../SOURCE_OF_TRUTH.md)). Covered by `tests/test_contextmap.py`.
