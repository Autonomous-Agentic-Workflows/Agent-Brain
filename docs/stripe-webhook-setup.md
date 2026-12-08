# Stripe Webhook Setup — 208 Fence and Gate (BETA / Safe Mode)

> **Receiver:** `http://127.0.0.1:18892` (loopback by default)  
> **Code:** `services/stripe_webhook_receiver.py`  
> **Env template:** `.env.example`

---

## Security (fail closed)

- **`STRIPE_WEBHOOK_SECRET` is required** for `POST /webhook`. Unsigned JSON is never accepted on `/webhook`.
- If the secret is unset, the process **refuses to start** unless **`ALLOW_UNSIGNED_DEV=1`** and the bind host is loopback (`127.0.0.1`, `localhost`, or `::1`). Even then, `/webhook` returns **503** until a secret is configured; use `POST /webhook/dev` for local JSON smoke tests only.
- **`POST /webhook/dev` is loopback-only per request:** the server checks `request.client.host` (127.0.0.0/8 or `::1`) and returns **403** for any other client IP. `X-Forwarded-For` and similar headers are **not** used, so binding `uvicorn` to `0.0.0.0` does not expose unsigned dev handling to the internet.
- **`ALLOW_UNSIGNED_DEV=1` is rejected** when binding to a non-loopback host (for example `0.0.0.0`).
- Set **`STRIPE_WEBHOOK_BIND_HOST`** explicitly in production; do not expose unsigned dev mode publicly.
- **Must land ORC-93 / this behavior before** deploying the public `webhook:` Procfile entry (PR #6).

---

## 1. Configure environment

Copy `.env.example` to `.env` and set at minimum:

```bash
STRIPE_WEBHOOK_SECRET=whsec_your_signing_secret_from_stripe_listen
STRIPE_ACCOUNT_ID=acct_your_account_id   # optional, for event log metadata
```

See `.env.example` for `ALLOW_UNSIGNED_DEV`, `STRIPE_WEBHOOK_BIND_HOST`, and related variables.

---

## 2. Start the receiver

```bash
# From the Agent-Brain repo root
python services/stripe_webhook_receiver.py
```

Or via uvicorn (respects `STRIPE_WEBHOOK_BIND_HOST` / `STRIPE_WEBHOOK_PORT` if set in the environment before import, or pass flags):

```bash
STRIPE_WEBHOOK_SECRET=whsec_your_secret \
  python -m uvicorn services.stripe_webhook_receiver:app --host 127.0.0.1 --port 18892
```

On startup you should see **Signature verification ENABLED** when `STRIPE_WEBHOOK_SECRET` is set.

---

## 3. Stripe CLI relay (test mode only)

In a **separate** terminal:

```bash
stripe listen --forward-to localhost:18892/webhook
```

Copy the printed `whsec_…` value into `STRIPE_WEBHOOK_SECRET`.

> **Never** run `stripe listen --live` or create live webhook endpoints without explicit approval.

---

## 4. Trigger test events

```bash
stripe trigger payment_intent.succeeded
stripe trigger invoice.paid
stripe trigger checkout.session.completed
```

Each event is signature-verified on `/webhook` and appended to the JSONL log (`STRIPE_EVENTS_LOG` or the default path for your OS).

---

## 5. Verify

```bash
curl http://127.0.0.1:18892/health
```

---

## 6. Run tests

```bash
pip install -r requirements.txt
python -m pytest tests/test_stripe_webhook.py -v
```

---

## Endpoints

| Method | Path            | Description |
|--------|-----------------|-------------|
| GET    | `/health`       | Health check — mode is `signed` or `unsigned_dev` |
| POST   | `/webhook`      | Stripe webhooks — **requires** valid `Stripe-Signature` and `STRIPE_WEBHOOK_SECRET` |
| POST   | `/webhook/dev`  | Local JSON smoke tests — `ALLOW_UNSIGNED_DEV=1`, startup bind loopback, **and** TCP client must be loopback (403 otherwise) |

---

## Environment variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `STRIPE_WEBHOOK_SECRET` | Yes (for `/webhook`) | (empty) | Stripe signing secret (`whsec_…`) |
| `ALLOW_UNSIGNED_DEV` | No | `0` | `1` = allow loopback startup without secret; `/webhook` still 503 |
| `STRIPE_WEBHOOK_BIND_HOST` | No | `127.0.0.1` | Bind address; must be loopback if `ALLOW_UNSIGNED_DEV=1` |
| `STRIPE_WEBHOOK_TOLERANCE_SECONDS` | No | `300` | Max age of webhook timestamp |
| `STRIPE_API_KEY` | No | (empty) | Test key only (`sk_test_…`). Live keys are refused. |
| `STRIPE_ACCOUNT_ID` | No | (empty) | Logged with each event when set |
| `STRIPE_WEBHOOK_PORT` | No | `18892` | Listen port |
| `STRIPE_EVENTS_LOG` | No | OS-specific default | JSONL events log path |

---

## Safety notes

- BETA mode refuses `sk_live_` API keys at startup.
- No webhook endpoints are created via the Stripe API from this repo.
- Prefer test-mode events (`livemode: false`) during development.