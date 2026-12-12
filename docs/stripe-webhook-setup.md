# Stripe Webhook Setup — 208 Fence and Gate (BETA / Safe Mode)

> **Receiver:** `http://127.0.0.1:18892` (configurable via `STRIPE_WEBHOOK_BIND_HOST`)  
> **Code:** `services/stripe_webhook_receiver.py`  
> **Env template:** `.env.example`

---

## Security (fail closed)

- **`STRIPE_WEBHOOK_SECRET` is required** to start the receiver and for every `POST /webhook` request.
- There is **no unsigned or dev bypass route**. Forged JSON is never accepted.
- Invalid, missing, or expired signatures return **400** with a generic `invalid signature` body (no Stripe error text or header values in responses or logs).
- **`STRIPE_WEBHOOK_TOLERANCE_SECONDS`** must be an integer from **1 to 600** (default **300**). Values outside that range prevent startup.
- **Must land ORC-93 / this behavior before** deploying the public `webhook:` Procfile entry (PR #6). Always set `STRIPE_WEBHOOK_SECRET` in that environment.

---

## 1. Configure environment

Copy `.env.example` to `.env` and set at minimum:

```bash
STRIPE_WEBHOOK_SECRET=whsec_your_signing_secret_from_stripe_listen
STRIPE_ACCOUNT_ID=acct_your_account_id   # optional, for event log metadata
```

---

## 2. Start the receiver

```bash
# From the Agent-Brain repo root
python services/stripe_webhook_receiver.py
```

Or via uvicorn (set `STRIPE_WEBHOOK_SECRET` in the environment before starting):

```bash
STRIPE_WEBHOOK_SECRET=whsec_your_secret \
  python -m uvicorn services.stripe_webhook_receiver:app --host 127.0.0.1 --port 18892
```

Startup fails immediately if `STRIPE_WEBHOOK_SECRET` is missing or tolerance is out of range.

---

## 3. Stripe CLI relay (test mode only)

In a **separate** terminal:

```bash
stripe listen --forward-to localhost:18892/webhook
```

Copy the printed `whsec_…` value into `STRIPE_WEBHOOK_SECRET`, then start (or restart) the receiver.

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

| Method | Path       | Description |
|--------|------------|-------------|
| GET    | `/health`  | Health check — mode is `signed` when running |
| POST   | `/webhook` | Stripe webhooks — requires valid `Stripe-Signature` |

---

## Environment variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `STRIPE_WEBHOOK_SECRET` | **Yes** | (empty) | Stripe signing secret (`whsec_…`); required to start |
| `STRIPE_WEBHOOK_TOLERANCE_SECONDS` | No | `300` | Webhook timestamp tolerance; integer **1–600** |
| `STRIPE_WEBHOOK_BIND_HOST` | No | `127.0.0.1` | Bind address |
| `STRIPE_API_KEY` | No | (empty) | Test key only (`sk_test_…`). Live keys are refused. |
| `STRIPE_ACCOUNT_ID` | No | (empty) | Logged with each event when set |
| `STRIPE_WEBHOOK_PORT` | No | `18892` | Listen port |
| `STRIPE_EVENTS_LOG` | No | OS-specific default | JSONL events log path |

---

## Safety notes

- BETA mode refuses `sk_live_` API keys at startup.
- No webhook endpoints are created via the Stripe API from this repo.
- Prefer test-mode events (`livemode: false`) during development.