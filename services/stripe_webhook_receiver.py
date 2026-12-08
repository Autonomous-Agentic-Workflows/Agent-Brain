"""
Stripe Webhook Receiver — 208 Fence and Gate (BETA / safe mode)
================================================================
FastAPI service that:
  • Accepts Stripe webhook events (payment_intent.succeeded, invoice.paid,
    checkout.session.completed, and any other event type).
  • Verifies the Stripe-Signature header using STRIPE_WEBHOOK_SECRET from env.
  • Refuses to start without STRIPE_WEBHOOK_SECRET (fail closed).
  • Appends verified events as JSONL to the configured events log path.
  • Exposes GET /health → 200

NEVER hardcodes keys.  NEVER creates live webhook endpoints.
"""
from __future__ import annotations

import json
import logging
import os
import sys
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Literal, Optional

import stripe
from fastapi import FastAPI, Header, HTTPException, Request
from pydantic import BaseModel

# ── Config ────────────────────────────────────────────────────────────────────

WEBHOOK_PORT = int(os.getenv("STRIPE_WEBHOOK_PORT", "18892"))
WEBHOOK_BIND_HOST = os.getenv("STRIPE_WEBHOOK_BIND_HOST", "127.0.0.1").strip()
WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "").strip()

WEBHOOK_TOLERANCE_MIN_SECONDS = 1
WEBHOOK_TOLERANCE_MAX_SECONDS = 600
WEBHOOK_TOLERANCE_DEFAULT_SECONDS = 300

INVALID_SIGNATURE_DETAIL = "invalid signature"
INVALID_SIGNATURE_LOG = "Webhook signature verification failed"

# BETA: only test keys, never live
STRIPE_API_KEY = os.getenv("STRIPE_API_KEY", "").strip()  # optional, test key only

# Cross-platform events log path.
_DEFAULT_EVENTS_LOG = r"C:\Users\jayla\data\stripe_events.jsonl"
_events_log_env = os.getenv("STRIPE_EVENTS_LOG", "")
if _events_log_env:
    EVENTS_LOG_PATH = Path(_events_log_env)
elif os.name == "nt":
    EVENTS_LOG_PATH = Path(_DEFAULT_EVENTS_LOG)
else:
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

WebhookMode = Literal["signed"]


def parse_webhook_tolerance_seconds(raw: str | None) -> int:
    """
    Parse STRIPE_WEBHOOK_TOLERANCE_SECONDS.

    Allowed range: 1–600 inclusive. Default 300 when unset or blank.
    """
    if raw is None or not str(raw).strip():
        return WEBHOOK_TOLERANCE_DEFAULT_SECONDS
    try:
        value = int(str(raw).strip())
    except ValueError as exc:
        raise RuntimeError(
            "STRIPE_WEBHOOK_TOLERANCE_SECONDS must be an integer between "
            f"{WEBHOOK_TOLERANCE_MIN_SECONDS} and {WEBHOOK_TOLERANCE_MAX_SECONDS}."
        ) from exc
    if value < WEBHOOK_TOLERANCE_MIN_SECONDS or value > WEBHOOK_TOLERANCE_MAX_SECONDS:
        raise RuntimeError(
            "STRIPE_WEBHOOK_TOLERANCE_SECONDS must be between "
            f"{WEBHOOK_TOLERANCE_MIN_SECONDS} and {WEBHOOK_TOLERANCE_MAX_SECONDS} "
            f"(got {value})."
        )
    return value


WEBHOOK_TOLERANCE_SECONDS = parse_webhook_tolerance_seconds(
    os.getenv("STRIPE_WEBHOOK_TOLERANCE_SECONDS")
)


def resolve_webhook_mode() -> WebhookMode:
    """Validate configuration and confirm signed webhook mode."""
    if not WEBHOOK_SECRET:
        raise RuntimeError(
            "STRIPE_WEBHOOK_SECRET is required. Set STRIPE_WEBHOOK_SECRET to your "
            "Stripe webhook signing secret (whsec_…). For local testing, run "
            "`stripe listen --forward-to localhost:<port>/webhook` and use the "
            "printed test-mode secret."
        )
    return "signed"


def assert_startup_configuration() -> WebhookMode:
    """Validate configuration; exit the process on failure (CLI entrypoint)."""
    try:
        return resolve_webhook_mode()
    except RuntimeError as exc:
        logger.error("%s", exc)
        sys.exit(1)


@asynccontextmanager
async def _lifespan(app: FastAPI):
    app.state.webhook_mode = resolve_webhook_mode()  # type: ignore[attr-defined]
    logger.info("Signature verification ENABLED (STRIPE_WEBHOOK_SECRET set).")
    yield


# ── Stripe SDK config (safe — only if test key provided) ─────────────────────
if STRIPE_API_KEY:
    if STRIPE_API_KEY.startswith("sk_live"):
        logger.error(
            "STRIPE_API_KEY is a LIVE key — refusing to use it in BETA mode. "
            "Set STRIPE_API_KEY to a test key (sk_test_…) or unset it."
        )
        STRIPE_API_KEY = ""
    else:
        stripe.api_key = STRIPE_API_KEY
        logger.info("Stripe SDK initialised with test key.")
else:
    logger.info("No STRIPE_API_KEY set — SDK calls disabled (webhook receive still works).")

# ── App ───────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="208 F&G Stripe Webhook Receiver",
    version="1.2.0",
    description="BETA-mode Stripe webhook receiver for the Fence Tool.",
    lifespan=_lifespan,
)


class HealthResponse(BaseModel):
    status: str
    mode: str
    timestamp: str
    events_logged: int


# ── Helpers ───────────────────────────────────────────────────────────────────

def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _current_mode(app: FastAPI) -> str:
    return getattr(app.state, "webhook_mode", "signed")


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
    Verify the Stripe-Signature header when WEBHOOK_SECRET is configured.

    Returns a dict with verified, mode, event, and a generic client_error if any.
    """
    if not WEBHOOK_SECRET:
        return {
            "verified": False,
            "mode": "signed",
            "event": None,
            "client_error": None,
            "service_unconfigured": True,
        }

    if not signature_header:
        return {
            "verified": False,
            "mode": "signed",
            "event": None,
            "client_error": INVALID_SIGNATURE_DETAIL,
            "service_unconfigured": False,
        }

    try:
        event = stripe.Webhook.construct_event(
            payload=payload,
            sig_header=signature_header,
            secret=WEBHOOK_SECRET,
            tolerance=WEBHOOK_TOLERANCE_SECONDS,
        )
        return {
            "verified": True,
            "mode": "signed",
            "event": event,
            "client_error": None,
            "service_unconfigured": False,
        }
    except stripe.error.SignatureVerificationError:
        return {
            "verified": False,
            "mode": "signed",
            "event": None,
            "client_error": INVALID_SIGNATURE_DETAIL,
            "service_unconfigured": False,
        }
    except Exception:
        return {
            "verified": False,
            "mode": "signed",
            "event": None,
            "client_error": INVALID_SIGNATURE_DETAIL,
            "service_unconfigured": False,
        }


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/health")
async def health() -> HealthResponse:
    mode = _current_mode(app)
    return HealthResponse(
        status="healthy",
        mode=mode,
        timestamp=_utcnow(),
        events_logged=_count_logged(),
    )


@app.post("/webhook")
async def stripe_webhook(
    request: Request,
    stripe_signature: Optional[str] = Header(None, alias="Stripe-Signature"),
):
    """Main webhook endpoint. Requires STRIPE_WEBHOOK_SECRET and a valid signature."""
    if not WEBHOOK_SECRET:
        logger.error(
            "Rejected webhook: STRIPE_WEBHOOK_SECRET is not configured (fail closed)."
        )
        raise HTTPException(
            status_code=503,
            detail="Webhook signature verification is not configured",
        )

    raw_body = await request.body()
    result = _verify_signature(raw_body, stripe_signature)

    if not result["verified"]:
        if result.get("service_unconfigured"):
            raise HTTPException(
                status_code=503,
                detail="Webhook signature verification is not configured",
            )
        logger.error("%s", INVALID_SIGNATURE_LOG)
        raise HTTPException(status_code=400, detail=INVALID_SIGNATURE_DETAIL)

    event_obj = result["event"]
    mode = result["mode"]

    if isinstance(event_obj, stripe.Event):
        event_id = event_obj.id
        event_type = event_obj.type
        event_data = event_obj.data.object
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
        logger.info(
            "Handled event %s (%s) — logged to %s",
            event_id,
            event_type,
            EVENTS_LOG_PATH,
        )
    else:
        logger.info(
            "Event %s (%s) logged (unhandled type) — %s",
            event_id,
            event_type,
            EVENTS_LOG_PATH,
        )

    return {
        "status": "received",
        "event_id": event_id,
        "type": event_type,
        "mode": mode,
    }


# ── Entrypoint ────────────────────────────────────────────────────────────────

def main():
    """Run the receiver with uvicorn."""
    import uvicorn

    mode = assert_startup_configuration()
    logger.info(
        "Starting Stripe webhook receiver on %s:%d (mode: %s)",
        WEBHOOK_BIND_HOST,
        WEBHOOK_PORT,
        mode,
    )
    uvicorn.run(
        app,
        host=WEBHOOK_BIND_HOST,
        port=WEBHOOK_PORT,
        log_level="info",
    )


if __name__ == "__main__":
    main()