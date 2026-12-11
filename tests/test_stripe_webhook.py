"""
Security-focused tests for the Stripe Webhook Receiver.

Uses a temp events log and fake whsec_* secrets generated in-test only.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import importlib
import json
import logging
import os
import secrets
import sys
import time
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

RECEIVER_ENV_KEYS = (
    "STRIPE_WEBHOOK_SECRET",
    "STRIPE_WEBHOOK_BIND_HOST",
    "STRIPE_EVENTS_LOG",
    "STRIPE_WEBHOOK_TOLERANCE_SECONDS",
)


def _fake_whsec() -> str:
    raw = secrets.token_bytes(24)
    return "whsec_" + base64.b64encode(raw).decode("ascii")


def _sign_payload(payload: bytes, secret: str, timestamp: int) -> str:
    """Match stripe.Webhook.construct_event HMAC (key = UTF-8 webhook secret)."""
    signed_payload = f"{timestamp}.{payload.decode('utf-8')}"
    signature = hmac.new(
        secret.encode("utf-8"),
        signed_payload.encode("utf-8"),
        digestmod=hashlib.sha256,
    ).hexdigest()
    return f"t={timestamp},v1={signature}"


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
            }
        },
    }


@pytest.fixture
def temp_events_log(tmp_path: Path) -> str:
    return str(tmp_path / "stripe_events.jsonl")


def _load_receiver_module(env: dict[str, str | None]):
    preserved = {k: os.environ.get(k) for k in RECEIVER_ENV_KEYS}
    try:
        for key in RECEIVER_ENV_KEYS:
            os.environ.pop(key, None)
        for key, value in env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        import services.stripe_webhook_receiver as mod

        importlib.reload(mod)
        return mod
    finally:
        for key in RECEIVER_ENV_KEYS:
            os.environ.pop(key, None)
        for key, value in preserved.items():
            if value is not None:
                os.environ[key] = value


def _signed_client(temp_events_log: str, **env: str | None):
    secret = env.pop("STRIPE_WEBHOOK_SECRET", None) or _fake_whsec()
    merged = {
        "STRIPE_WEBHOOK_SECRET": secret,
        "STRIPE_EVENTS_LOG": temp_events_log,
        "STRIPE_WEBHOOK_BIND_HOST": "127.0.0.1",
        **env,
    }
    mod = _load_receiver_module(merged)
    mod.EVENTS_LOG_PATH = Path(temp_events_log)
    return TestClient(mod.app), secret, mod


@pytest.fixture
def client_signed(temp_events_log: str):
    client, secret, mod = _signed_client(temp_events_log)
    with client:
        yield client, secret, mod


def test_valid_signature_accepted(client_signed, temp_events_log: str):
    client, secret, _mod = client_signed
    event = _make_test_event("invoice.paid")
    payload = json.dumps(event).encode("utf-8")
    ts = int(time.time())
    sig_header = _sign_payload(payload, secret, ts)

    resp = client.post(
        "/webhook",
        content=payload,
        headers={
            "Content-Type": "application/json",
            "Stripe-Signature": sig_header,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "received"
    assert body["mode"] == "signed"

    lines = Path(temp_events_log).read_text(encoding="utf-8").strip().splitlines()
    record = json.loads(lines[-1])
    assert record["verified"] is True
    assert record["mode"] == "signed"


def test_bad_signature_returns_400_without_leaks(client_signed, caplog):
    client, secret, _mod = client_signed
    caplog.set_level(logging.ERROR)
    event = _make_test_event()
    payload = json.dumps(event).encode("utf-8")
    sig_header = "t=1234567890,v1=deadbeefcafebabe"
    resp = client.post(
        "/webhook",
        content=payload,
        headers={
            "Content-Type": "application/json",
            "Stripe-Signature": sig_header,
        },
    )
    assert resp.status_code == 400
    assert resp.json()["detail"] == "invalid signature"
    assert secret not in resp.text
    assert sig_header not in caplog.text
    assert "deadbeef" not in caplog.text
    assert "SignatureVerificationError" not in caplog.text


def test_missing_signature_header_returns_400(client_signed):
    client, _secret, _mod = client_signed
    event = _make_test_event()
    resp = client.post("/webhook", json=event)
    assert resp.status_code == 400
    assert resp.json()["detail"] == "invalid signature"


def test_stale_timestamp_one_hour_returns_400(client_signed):
    client, secret, mod = client_signed
    event = _make_test_event()
    payload = json.dumps(event).encode("utf-8")
    stale_ts = int(time.time()) - 3600
    sig_header = _sign_payload(payload, secret, stale_ts)

    resp = client.post(
        "/webhook",
        content=payload,
        headers={
            "Content-Type": "application/json",
            "Stripe-Signature": sig_header,
        },
    )
    assert resp.status_code == 400
    assert resp.json()["detail"] == "invalid signature"


def test_stale_timestamp_thirty_days_returns_400(temp_events_log: str):
    client, secret, mod = _signed_client(temp_events_log)
    event = _make_test_event()
    payload = json.dumps(event).encode("utf-8")
    stale_ts = int(time.time()) - (30 * 24 * 60 * 60)
    sig_header = _sign_payload(payload, secret, stale_ts)
    with client:
        resp = client.post(
            "/webhook",
            content=payload,
            headers={
                "Content-Type": "application/json",
                "Stripe-Signature": sig_header,
            },
        )
    assert resp.status_code == 400
    assert resp.json()["detail"] == "invalid signature"


def test_webhook_dev_route_removed(client_signed):
    client, _secret, _mod = client_signed
    resp = client.post("/webhook/dev", json=_make_test_event())
    assert resp.status_code == 404


def test_loopback_client_cannot_use_removed_webhook_dev(temp_events_log: str):
    """Simulated local proxy: loopback TCP client still has no unsigned bypass."""
    client, _secret, _mod = _signed_client(
        temp_events_log, STRIPE_WEBHOOK_BIND_HOST="0.0.0.0"
    )
    loopback = TestClient(_mod.app, client=("127.0.0.1", 50000))
    with loopback:
        resp = loopback.post("/webhook/dev", json=_make_test_event())
    assert resp.status_code == 404


def test_unset_secret_refuses_startup():
    mod = _load_receiver_module(
        {
            "STRIPE_WEBHOOK_SECRET": "",
            "STRIPE_WEBHOOK_BIND_HOST": "127.0.0.1",
        }
    )
    with pytest.raises(RuntimeError):
        mod.resolve_webhook_mode()


def test_unset_secret_testclient_lifespan_fails(temp_events_log: str):
    mod = _load_receiver_module(
        {
            "STRIPE_WEBHOOK_SECRET": "",
            "STRIPE_EVENTS_LOG": temp_events_log,
        }
    )
    with pytest.raises(RuntimeError):
        with TestClient(mod.app):
            pass


@pytest.mark.parametrize(
    "tolerance",
    ["0", "-1", "601", "not-an-int"],
)
def test_invalid_tolerance_refuses_module_load(tolerance: str):
    with pytest.raises(RuntimeError):
        _load_receiver_module(
            {
                "STRIPE_WEBHOOK_SECRET": _fake_whsec(),
                "STRIPE_WEBHOOK_TOLERANCE_SECONDS": tolerance,
            }
        )


def test_tolerance_default_when_unset(temp_events_log: str):
    mod = _load_receiver_module(
        {
            "STRIPE_WEBHOOK_SECRET": _fake_whsec(),
            "STRIPE_EVENTS_LOG": temp_events_log,
            "STRIPE_WEBHOOK_TOLERANCE_SECONDS": None,
        }
    )
    assert mod.WEBHOOK_TOLERANCE_SECONDS == 300


def test_main_unified_api_has_no_stripe_webhook_routes():
    """PR #9 unified brain must not expose unsigned Stripe ingress on main:app."""
    from main import app

    paths = {getattr(route, "path", None) for route in app.routes}
    assert "/webhook" not in paths
    assert "/webhook/dev" not in paths


def test_assert_startup_exits_when_misconfigured():
    mod = _load_receiver_module(
        {
            "STRIPE_WEBHOOK_SECRET": "",
            "STRIPE_WEBHOOK_BIND_HOST": "127.0.0.1",
        }
    )
    with patch.object(mod.sys, "exit") as mock_exit:
        mod.assert_startup_configuration()
        mock_exit.assert_called_once_with(1)