# Stripe Webhook Setup — 208 Fence and Gate (BETA / Safe Mode)

> **Account:** `acct_1SaLhrK0SmOAVeBS` (LIVE — do NOT create live webhooks)
> **Receiver:** `http://127.0.0.1:18892`  
> **Events log:** `C:\Users\jayla\data\stripe_events.jsonl`  
> **Receiver code:** `C:\Users\jayla\Agent-Brain\services\stripe_webhook_receiver.py`

---

## 1. Start the Receiver

```powershell
# Windows PowerShell (from C:\Users\jayla\Agent-Brain)
cd C:\Users\jayla\Agent-Brain
python services\stripe_webhook_receiver.py
```

Or via uvicorn:

```powershell
python -m uvicorn services.stripe_webhook_receiver:app --host 127.0.0.1 --port 18892
```

The receiver starts in **dev mode** if `STRIPE_WEBHOOK_SECRET` is not set (logs a warning).  
To enable signature verification, set the secret (see step 3).

---

## 2. Start the Stripe CLI Relay (test mode only)

The Stripe CLI (`@stripe/cli` v1.50.3) is installed via npm at:
`C:\Users\jayla\AppData\Roaming\npm\node_modules\@stripe\cli`

In a **separate** terminal:

```powershell
# Forward Stripe test events to the local receiver
stripe listen --forward-to localhost:18892/webhook
```

This prints a `whsec_...` signing secret — copy it.

> ⚠️ **NEVER** run `stripe listen --live` or create webhook endpoints via the API
> in live mode without explicit approval. This setup is BETA / test-only.

---

## 3. Enable Signature Verification

Set the webhook secret from step 2 as an environment variable:

```powershell
# PowerShell (current session)
$env:STRIPE_WEBHOOK_SECRET = "whsec_your_secret_from_stripe_listen"

# Then start the receiver
python services\stripe_webhook_receiver.py
```

Or persist it:

```powershell
[Environment]::SetEnvironmentVariable("STRIPE_WEBHOOK_SECRET", "whsec_your_secret", "User")
```

The receiver will log `✅ Signature verification ENABLED` on startup.

---

## 4. Trigger Test Events

```powershell
# In another terminal
stripe trigger payment_intent.succeeded
stripe trigger invoice.paid
stripe trigger checkout.session.completed
```

Each event will be:
1. Forwarded to `localhost:18892/webhook`
2. Signature-verified (if secret set)
3. Appended to `C:\Users\jayla\data\stripe_events.jsonl`

---

## 5. Verify

```powershell
# Health check
curl http://127.0.0.1:18892/health

# Check events log
type C:\Users\jayla\data\stripe_events.jsonl
```

---

## 6. Run Tests

```powershell
cd C:\Users\jayla\Agent-Brain
python -m pytest tests\test_stripe_webhook.py -v
```

Expected: 6 passed.

---

## Endpoints

| Method | Path            | Description                                    |
|--------|-----------------|------------------------------------------------|
| GET    | `/health`       | Health check — returns 200, mode, event count  |
| POST   | `/webhook`      | Main Stripe webhook endpoint (signed or dev)    |
| POST   | `/webhook/dev`  | Dev bypass — accepts raw JSON, no signature     |

---

## Environment Variables

| Variable                 | Required | Default                                          | Description                        |
|--------------------------|----------|--------------------------------------------------|------------------------------------|
| `STRIPE_WEBHOOK_SECRET`  | No       | (empty → dev mode)                               | Stripe webhook signing secret      |
| `STRIPE_API_KEY`         | No       | (empty → SDK calls disabled)                     | Test key only (sk_test_…). Live keys are refused. |
| `STRIPE_ACCOUNT_ID`      | No       | `acct_1SaLhrK0SmOAVeBS`                          | Logged with each event             |
| `STRIPE_WEBHOOK_PORT`    | No       | `18892`                                          | Port to listen on                  |
| `STRIPE_EVENTS_LOG`      | No       | `C:\Users\jayla\data\stripe_events.jsonl`        | JSONL events log path              |

---

## Safety Notes

- **BETA MODE**: The receiver refuses `sk_live_` API keys at startup.
- No webhook endpoints are created via the Stripe API.
- All test events have `livemode: false`.
- The `stripe listen` command only forwards test-mode events by default.
- To go live: coordinate with the account owner and use the Stripe Dashboard to create a webhook endpoint pointing to your production URL (not localhost).