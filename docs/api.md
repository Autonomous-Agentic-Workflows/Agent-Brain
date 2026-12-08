# Agent-Brain API

Defined in `main.py`. Interactive docs are served by FastAPI at `/docs` and `/redoc` when the app is running.

The app title in code is "208 Fence and Gate — Autonomous Business Engine", version 2.0.0.

## `GET /`

Service status JSON, including the business name, a status flag, and the list of supported fence material keys. It also echoes the configured Stripe account id field — keep responses off shared logs if that is sensitive in your environment.

## `GET /health`

Returns `{"status": "healthy", "timestamp": "<UTC ISO-8601>"}`.

## `POST /quote/fence`

Creates an in-memory fence quote (it does not call Stripe in this handler). Request body (`QuoteRequest`):

| Field | Type | Notes |
| --- | --- | --- |
| `linear_feet` | number, required, > 0 | Total length to price |
| `fence_type` | string | One of `cedar_privacy` (default), `cedar_good_neighbor`, `chain_link`, `vinyl_privacy`, `ornamental_iron` |
| `walk_gates` | integer, >= 0 | Default 1 |
| `drive_gates` | integer, >= 0 | Default 0 |
| `customer_name` | string, optional | |
| `customer_email` | string, optional | |
| `customer_phone` | string, optional | |
| `property_address` | string, optional | |
| `include_tearout` | boolean | If true, adds a per-foot tear-out line |

The response includes project specs, a subtotal, a 50% deposit figure, and a placeholder Stripe checkout object. After the response is built, the app attempts to append the record to `LEADS_LOG_PATH` and to POST a short alert to `{OPENCLAW_URL}/events`. Those side effects fail silently if the file or URL is unavailable.

Rates and gate prices are constants in `main.py`.

## Other services

These are separate modules, not routes on `main:app` unless you start them on their own:

- `services/audit_service.py` — audit records and Merkle-style hashing used by `tests/test_audit_service.py`.
- `services/stripe_webhook_receiver.py` — Stripe webhook receiver. See [stripe-webhook-setup.md](stripe-webhook-setup.md).
- `services/kepler_watch.py` — helper used by the broader 208 Fence tooling.
- `context/contextmap.py` — legacy shared context map in this repo; canonical memory lives in Origin `conor-gomes/agent-brain` ([SOURCE_OF_TRUTH.md](../SOURCE_OF_TRUTH.md)). Covered by `tests/test_contextmap.py`.
