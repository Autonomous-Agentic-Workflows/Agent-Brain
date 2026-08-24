"""
Smoke tests for the Stripe Webhook Receiver (BETA / safe mode).

Verifies:
  1. /health returns 200 and reports mode.
  2. A dev-mode POST to /webhook (no secret) lands in stripe_events.jsonl.
  3. A synthetically-signed event (with a test secret) verifies and lands.
  4. The /webhook/dev bypass endpoint works.
  5. A bad signature is rejected with 400.

Uses a temp events log so the real C:\\Users\\jayla\\data\\stripe_events.jsonl
is not polluted by test runs.
"""
import json
import os
import sys
import time
import hmac
import hashlib
import base64
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

# Ensure Agent-Brain root on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def temp_events_log(tmp_path: Path):
    """Provide a temp events log path so we don't clobber the real file."""
    log_file = tmp_path / "stripe_events.jsonl"
    return str(log_file)


@pytest.fixture
def client_dev(temp_events_log):
    """Client with NO webhook secret (dev/unsigned mode)."""
    import services.stripe_webhook_receiver as mod
    # Patch module-level config
    old_secret = mod.WEBHOOK_SECRET
    old_log = mod.EVENTS_LOG_PATH
    mod.WEBHOOK_SECRET = ""
    mod.EVENTS_LOG_PATH = Path(temp_events_log)
    # Re-import app so config takes effect
    with patch.object(mod, "WEBHOOK_SECRET", ""), patch.object(mod, "EVENTS_LOG_PATH", Path(temp_events_log)):
        c = TestClient(mod.app)
        yield c
    mod.WEBHOOK_SECRET = old_secret
    mod.EVENTS_LOG_PATH = old_log


@pytest.fixture
def client_signed(temp_events_log):
    """Client WITH a test webhook secret (signed mode)."""
    import services.stripe_webhook_receiver as mod
    test_secret = "whsec_test_smoke_12345"
    old_secret = mod.WEBHOOK_SECRET
    old_log = mod.EVENTS_LOG_PATH
    mod.WEBHOOK_SECRET = test_secret
    mod.EVENTS_LOG_PATH = Path(temp_events_log)
    with patch.object(mod, "WEBHOOK_SECRET", test_secret), \
         patch.object(mod, "EVENTS_LOG_PATH", Path(temp_events_log)):
        c = TestClient(mod.app)
        yield c, test_secret
    mod.WEBHOOK_SECRET = old_secret
    mod.EVENTS_LOG_PATH = old_log


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_test_event(event_type: str = "payment_intent.succeeded") -> dict:
    return {
        "id": f"evt_test_{int(time.time())}",
        "object": "event",
        "type": event_type,
        "created": int(time.time()),
        "livemode": False,
        "data": {
            "object": {
                "id": f"pi_test_{int(time.time())}",
                "object": "payment_intent",
                "amount": 50000,
                "currency": "usd",
                "status": "succeeded",
                "customer": "cus_test_123",
            }
        },
    }


def _sign_payload(payload: bytes, secret: str, timestamp: int) -> str:
    """Create a valid Stripe-Signature header for the given payload."""
    signed_payload = f"{timestamp}.{payload.decode('utf-8')}"
    signature = hmac.new(
        key=secret.encode("utf-8"),
        msg=signed_payload.encode("utf-8"),
        digestmod=hashlib.sha256,
    ).hexdigest()
    return f"t={timestamp},v1={signature}"


# ── Tests ─────────────────────────────────────────────────────────────────────

def test_health_dev_mode(client_dev):
    """GET /health returns 200 and reports dev mode."""
    resp = client_dev.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "healthy"
    assert body["mode"] == "dev"


def test_dev_mode_event_lands_in_log(client_dev, temp_events_log):
    """POST a dev-mode event to /webhook (no secret) and confirm it lands in the JSONL."""
    event = _make_test_event("payment_intent.succeeded")
    resp = client_dev.post(
        "/webhook",
        json=event,
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "received"
    assert body["type"] == "payment_intent.succeeded"
    assert body["mode"] == "dev"

    # Read the log file
    log_path = Path(temp_events_log)
    assert log_path.exists(), f"Events log {log_path} was not created"
    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) >= 1
    record = json.loads(lines[-1])
    assert record["type"] == "payment_intent.succeeded"
    assert record["verified"] is True
    assert record["mode"] == "dev"
    assert record["data"]["amount"] == 50000


def test_signed_event_lands_in_log(client_signed, temp_events_log):
    """POST a properly signed event and confirm it verifies + lands in the JSONL."""
    c, secret = client_signed
    event = _make_test_event("invoice.paid")
    payload = json.dumps(event).encode("utf-8")
    ts = int(time.time())
    sig_header = _sign_payload(payload, secret, ts)

    resp = c.post(
        "/webhook",
        content=payload,
        headers={"Content-Type": "application/json", "Stripe-Signature": sig_header},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "received"
    assert body["type"] == "invoice.paid"
    assert body["mode"] == "signed"

    log_path = Path(temp_events_log)
    assert log_path.exists()
    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) >= 1
    record = json.loads(lines[-1])
    assert record["type"] == "invoice.paid"
    assert record["verified"] is True
    assert record["mode"] == "signed"


def test_bad_signature_rejected(client_signed):
    """A tampered signature is rejected with 400."""
    c, secret = client_signed
    event = _make_test_event("checkout.session.completed")
    payload = json.dumps(event).encode("utf-8")
    bad_sig = "t=1234567890,v1=deadbeef"

    resp = c.post(
        "/webhook",
        content=payload,
        headers={"Content-Type": "application/json", "Stripe-Signature": bad_sig},
    )
    assert resp.status_code == 400


def test_dev_bypass_endpoint(client_signed, temp_events_log):
    """The /webhook/dev bypass endpoint accepts raw JSON without signature."""
    c, _ = client_signed
    event = _make_test_event("checkout.session.completed")
    resp = c.post("/webhook/dev", json=event)
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "received"
    assert body["type"] == "checkout.session.completed"
    assert body["mode"] == "dev-bypass"

    log_path = Path(temp_events_log)
    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    record = json.loads(lines[-1])
    assert record["mode"] == "dev-bypass"
    assert record["verified"] is False


def test_checkout_session_completed_dev(client_dev, temp_events_log):
    """Specifically test checkout.session.completed event in dev mode."""
    event = _make_test_event("checkout.session.completed")
    # Override data object for checkout session
    event["data"]["object"] = {
        "id": "cs_test_123",
        "object": "checkout.session",
        "payment_status": "paid",
        "amount_total": 25000,
        "currency": "usd",
    }
    resp = client_dev.post("/webhook", json=event)
    assert resp.status_code == 200
    assert resp.json()["type"] == "checkout.session.completed"

    lines = Path(temp_events_log).read_text(encoding="utf-8").strip().splitlines()
    record = json.loads(lines[-1])
    assert record["data"]["payment_status"] == "paid"