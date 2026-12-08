"""
Stripe Webhook Receiver — 208 Fence and Gate (BETA / safe mode)
================================================================
FastAPI service that:
  • Accepts Stripe webhook events (payment_intent.succeeded, invoice.paid,
    checkout.session.completed, and any other event type).
  • Verifies the Stripe-Signature header using STRIPE_WEBHOOK_SECRET from env.
  • Fails closed when no secret is configured (503 on /webhook).
  • Optionally allows local-only unsigned startup via ALLOW_UNSIGNED_DEV=1 on loopback.
  • Appends verified events as JSONL to the configured events log path.
  • Exposes GET /health → 200

NEVER hardcodes keys.  NEVER creates live webhook endpoints.
"""
from __future__ import annotations

import ipaddress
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
ALLOW_UNSIGNED_DEV = os.getenv("ALLOW_UNSIGNED_DEV", "").strip() == "1"
WEBHOOK_TOLERANCE_SECONDS = int(os.getenv("STRIPE_WEBHOOK_TOLERANCE_SECONDS", "300"))
# BETA: only test keys, never live
STRIPE_API_KEY = os.getenv("STRIPE_API_KEY", "").strip()  # optional, test key only

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})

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

WebhookMode = Literal["signed", "unsigned_dev"]


def is_loopback_host(host: str) -> bool:
    return host.strip().lower() in LOOPBACK_HOSTS


def is_loopback_client_host(host: str) -> bool:
    """
    True when the TCP client IP is loopback (127.0.0.0/8 or ::1).
    Uses only the address string from ASGI scope; never proxy headers.
    """
    normalized = host.strip()
    if normalized.lower() in LOOPBACK_HOSTS:
        return True
    try:
        return ipaddress.ip_address(normalized).is_loopback
    except ValueError:
        return False


def _require_loopback_client(request: Request) -> None:
    """Reject non-loopback callers for unsigned dev endpoints."""
    client = request.client
    if client is None or not is_loopback_client_host(client.host):
        peer = client.host if client is not None else "unknown"
        logger.warning("Rejected non-loopback client %s for unsigned dev access", peer)
        raise HTTPException(
            status_code=403,
            detail="Unsigned dev endpoints are only allowed from loopback clients",
        )


def resolve_webhook_mode() -> WebhookMode:
    """
    Determine how the receiver may operate.

    Raises RuntimeError when configuration is unsafe (missing secret and unsigned
    dev is not explicitly permitted on loopback).
    """
    if WEBHOOK_SECRET:
        return "signed"
    if ALLOW_UNSIGNED_DEV and is_loopback_host(WEBHOOK_BIND_HOST):
        logger.warning(
            "⚠️  ALLOW_UNSIGNED_DEV=1 on loopback (%s): service will START but "
            "POST /webhook returns 503 without STRIPE_WEBHOOK_SECRET. "
            "Use POST /webhook/dev for local JSON smoke tests only. "
            "NEVER expose this bind to the public internet.",
            WEBHOOK_BIND_HOST,
        )
        return "unsigned_dev"
    if ALLOW_UNSIGNED_DEV and not is_loopback_host(WEBHOOK_BIND_HOST):
        raise RuntimeError(
            "ALLOW_UNSIGNED_DEV=1 is only permitted when binding to loopback "
            f"(127.0.0.1, localhost, or ::1). Current STRIPE_WEBHOOK_BIND_HOST="
            f"{WEBHOOK_BIND_HOST!r}."
        )
    raise RuntimeError(
        "STRIPE_WEBHOOK_SECRET is required. Set STRIPE_WEBHOOK_SECRET to your "
        "Stripe webhook signing secret (whsec_…). For localhost-only smoke tests "
        "without verification, set ALLOW_UNSIGNED_DEV=1 and bind to loopback; "
        "/webhook will still return 503 until a secret is configured."
    )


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
    if app.state.webhook_mode == "signed":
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
    version="1.1.0",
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

    Returns a dict with verified, mode, event, error.
    """
    if not WEBHOOK_SECRET:
        return {
            "verified": False,
            "mode": "unsigned_dev",
            "event": None,
            "error": "STRIPE_WEBHOOK_SECRET is not configured",
        }

    if not signature_header:
        return {
            "verified": False,
            "mode": "signed",
            "event": None,
            "error": "missing Stripe-Signature header",
        }

    try:
        event = stripe.Webhook.construct_event(
            payload=payload,
            sig_header=signature_header,
            secret=WEBHOOK_SECRET,
            tolerance=WEBHOOK_TOLERANCE_SECONDS,
        )
        return {"verified": True, "mode": "signed", "event": event, "error": None}
    except stripe.error.SignatureVerificationError as exc:
        return {
            "verified": False,
            "mode": "signed",
            "event": None,
            "error": f"signature verification failed: {exc}",
        }
    except Exception as exc:
        return {
            "verified": False,
            "mode": "signed",
            "event": None,
            "error": f"verification error: {exc}",
        }


def _unsigned_dev_enabled(app: FastAPI) -> bool:
    return _current_mode(app) == "unsigned_dev"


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
        logger.error("Event rejected: %s", result["error"])
        raise HTTPException(status_code=400, detail=result["error"])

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


@app.post("/webhook/dev")
async def stripe_webhook_dev(request: Request):
    """
    Loopback-only dev helper: accepts raw JSON without signature when unsigned dev
    mode is active. Not available when signature verification is enabled.
    """
    if not _unsigned_dev_enabled(app):
        raise HTTPException(
            status_code=503,
            detail="Dev bypass is only available in ALLOW_UNSIGNED_DEV loopback mode",
        )

    _require_loopback_client(request)

    raw_body = await request.body()
    try:
        event_dict = json.loads(raw_body)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"JSON parse failed: {exc}") from exc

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
    logger.info("Dev-bypass event %s (%s) logged.", event_id, event_type)
    return {
        "status": "received",
        "event_id": event_id,
        "type": event_type,
        "mode": "dev-bypass",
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