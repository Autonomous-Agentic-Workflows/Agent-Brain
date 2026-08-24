"""
Stripe Webhook Receiver — 208 Fence and Gate (BETA / safe mode)
================================================================
FastAPI service on http://127.0.0.1:18892 that:
  • Accepts Stripe webhook events (payment_intent.succeeded, invoice.paid,
    checkout.session.completed, and any other event type).
  • Verifies the Stripe-Signature header using STRIPE_WEBHOOK_SECRET from env.
  • Falls back to unsigned / dev mode (clearly logged) when no secret is set.
  • Appends parsed events as JSONL to C:\\Users\\jayla\\data\\stripe_events.jsonl
  • Exposes GET /health → 200

NEVER hardcodes keys.  NEVER creates live webhook endpoints.
"""
from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import stripe
from fastapi import FastAPI, Header, HTTPException, Request
from pydantic import BaseModel

# ── Config ────────────────────────────────────────────────────────────────────

WEBHOOK_PORT = int(os.getenv("STRIPE_WEBHOOK_PORT", "18892"))
WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "").strip()
# BETA: only test keys, never live
STRIPE_API_KEY = os.getenv("STRIPE_API_KEY", "").strip()  # optional, test key only

# Cross-platform events log path.
# On Windows: C:\Users\jayla\data\stripe_events.jsonl
# On WSL/Linux: /mnt/c/Users/jayla/data/stripe_events.jsonl
_DEFAULT_EVENTS_LOG = r"C:\Users\jayla\data\stripe_events.jsonl"
_events_log_env = os.getenv("STRIPE_EVENTS_LOG", "")
if _events_log_env:
    EVENTS_LOG_PATH = Path(_events_log_env)
elif os.name == "nt":
    EVENTS_LOG_PATH = Path(_DEFAULT_EVENTS_LOG)
else:
    # WSL / Linux — translate the Windows path
    EVENTS_LOG_PATH = Path("/mnt/c/Users/jayla/data/stripe_events.jsonl")

# Event types we explicitly handle (others are still logged)
HANDLED_EVENT_TYPES = {
    "payment_intent.succeeded",
    "invoice.paid",
    "checkout.session.completed",
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] stripe-webhook: %(message)s",
)
logger = logging.getLogger("stripe_webhook_receiver")

# ── Stripe SDK config (safe — only if test key provided) ─────────────────────
if STRIPE_API_KEY:
    if STRIPE_API_KEY.startswith("sk_live"):
        logger.error("❌  STRIPE_API_KEY is a LIVE key — refusing to use it in BETA mode. "
                      "Set STRIPE_API_KEY to a test key (sk_test_…) or unset it.")
        STRIPE_API_KEY = ""  # force-disable
    else:
        stripe.api_key = STRIPE_API_KEY
        logger.info("Stripe SDK initialised with test key.")
else:
    logger.info("No STRIPE_API_KEY set — SDK calls disabled (webhook receive still works).")

if WEBHOOK_SECRET:
    logger.info("✅  Signature verification ENABLED (STRIPE_WEBHOOK_SECRET present).")
else:
    logger.warning("⚠️  STRIPE_WEBHOOK_SECRET not set — running in UNSIGNED / DEV mode. "
                   "All incoming events will be accepted WITHOUT signature verification. "
                   "Set STRIPE_WEBHOOK_SECRET for production use.")

# ── App ───────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="208 F&G Stripe Webhook Receiver",
    version="1.0.0",
    description="BETA-mode Stripe webhook receiver for the Fence Tool. Port 18892.",
)


class HealthResponse(BaseModel):
    status: str
    mode: str
    timestamp: str
    events_logged: int


# ── Helpers ───────────────────────────────────────────────────────────────────

def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _append_event(record: Dict[str, Any]) -> None:
    """Append a parsed event record to the JSONL log (create with parents)."""
    EVENTS_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(EVENTS_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, default=str, ensure_ascii=False) + "\n")


def _count_logged() -> int:
    """Count lines in the events log (0 if file absent)."""
    if not EVENTS_LOG_PATH.exists():
        return 0
    with open(EVENTS_LOG_PATH, "r", encoding="utf-8") as f:
        return sum(1 for _ in f)


def _verify_signature(payload: bytes, signature_header: Optional[str]) -> Dict[str, Any]:
    """
    Verify the Stripe-Signature header.

    Returns a dict with:
      verified: bool
      mode: "signed" | "dev"
      event: parsed event dict (on success)
      error: str (on failure)
    """
    if not WEBHOOK_SECRET:
        # Dev / unsigned mode — parse JSON directly, no verification
        try:
            event_dict = json.loads(payload)
        except Exception as exc:
            return {"verified": False, "mode": "dev", "event": None,
                    "error": f"dev-mode JSON parse failed: {exc}"}
        return {"verified": True, "mode": "dev", "event": event_dict, "error": None}

    if not signature_header:
        return {"verified": False, "mode": "signed", "event": None,
                "error": "missing Stripe-Signature header"}

    try:
        event = stripe.Webhook.construct_event(
            payload=payload,
            sig_header=signature_header,
            secret=WEBHOOK_SECRET,
        )
        return {"verified": True, "mode": "signed", "event": event,
                "error": None}
    except stripe.error.SignatureVerificationError as exc:
        return {"verified": False, "mode": "signed", "event": None,
                "error": f"signature verification failed: {exc}"}
    except Exception as exc:
        return {"verified": False, "mode": "signed", "event": None,
                "error": f"verification error: {exc}"}


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/health")
async def health() -> HealthResponse:
    return HealthResponse(
        status="healthy",
        mode="signed" if WEBHOOK_SECRET else "dev",
        timestamp=_utcnow(),
        events_logged=_count_logged(),
    )


@app.post("/webhook")
async def stripe_webhook(
    request: Request,
    stripe_signature: Optional[str] = Header(None, alias="Stripe-Signature"),
):
    """Main webhook endpoint. Verifies signature (or dev mode), logs the event."""
    raw_body = await request.body()

    result = _verify_signature(raw_body, stripe_signature)

    if not result["verified"]:
        logger.error("🚫  Event rejected: %s", result["error"])
        raise HTTPException(status_code=400, detail=result["error"])

    event_obj = result["event"]
    mode = result["mode"]

    # Normalise: construct_event returns a Stripe Event object; dev mode returns a dict
    if isinstance(event_obj, stripe.Event):
        event_id = event_obj.id
        event_type = event_obj.type
        event_data = event_obj.data.object  # dict-like
        # stripe-python >=7: _to_dict_recursive(); older: to_dict_recursive()
        if hasattr(event_obj, "_to_dict_recursive"):
            event_dict = event_obj._to_dict_recursive()
        elif hasattr(event_obj, "to_dict_recursive"):
            event_dict = event_obj.to_dict_recursive()
        else:
            event_dict = {"id": event_id, "type": event_type}
    elif isinstance(event_obj, dict):
        event_id = event_obj.get("id", "evt_unknown")
        event_type = event_obj.get("type", "unknown")
        event_data = event_obj.get("data", {}).get("object", {})
        event_dict = event_obj
    else:
        event_id = "evt_unknown"
        event_type = "unknown"
        event_data = {}
        event_dict = {"raw": str(event_obj)}

    # Build the log record
    record: Dict[str, Any] = {
        "event_id": event_id,
        "type": event_type,
        "mode": mode,
        "verified": True,
        "received_at": _utcnow(),
        "account": os.getenv("STRIPE_ACCOUNT_ID", ""),
        "data": event_data,
        "raw_event": event_dict,
    }

    _append_event(record)

    if event_type in HANDLED_EVENT_TYPES:
        logger.info("✅  Handled event %s (%s) — logged to %s",
                     event_id, event_type, EVENTS_LOG_PATH)
    else:
        logger.info("📝  Event %s (%s) logged (unhandled type) — %s",
                     event_id, event_type, EVENTS_LOG_PATH)

    return {
        "status": "received",
        "event_id": event_id,
        "type": event_type,
        "mode": mode,
    }


@app.post("/webhook/dev")
async def stripe_webhook_dev(request: Request):
    """
    Convenience dev-only endpoint that accepts raw JSON without any signature.
    Useful for quick smoke tests when no Stripe-Signature is available.
    Works even when WEBHOOK_SECRET is set (for testing the logging path).
    """
    raw_body = await request.body()
    try:
        event_dict = json.loads(raw_body)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"JSON parse failed: {exc}")

    event_id = event_dict.get("id", "evt_dev_unknown")
    event_type = event_dict.get("type", "unknown")
    event_data = event_dict.get("data", {}).get("object", {})

    record: Dict[str, Any] = {
        "event_id": event_id,
        "type": event_type,
        "mode": "dev-bypass",
        "verified": False,
        "received_at": _utcnow(),
        "account": os.getenv("STRIPE_ACCOUNT_ID", ""),
        "data": event_data,
        "raw_event": event_dict,
    }
    _append_event(record)
    logger.info("🔧  Dev-bypass event %s (%s) logged.", event_id, event_type)
    return {"status": "received", "event_id": event_id, "type": event_type, "mode": "dev-bypass"}


# ── Entrypoint ────────────────────────────────────────────────────────────────

def main():
    """Run the receiver with uvicorn."""
    import uvicorn
    logger.info("Starting Stripe webhook receiver on 127.0.0.1:%d (mode: %s)",
                WEBHOOK_PORT, "signed" if WEBHOOK_SECRET else "dev")
    uvicorn.run(app, host="127.0.0.1", port=WEBHOOK_PORT, log_level="info")


if __name__ == "__main__":
    main()