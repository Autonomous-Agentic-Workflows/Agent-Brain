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
    "ALLOW_UNSIGNED_DEV",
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


@pytest.fixture
def client_signed(temp_events_log: str):
    secret = _fake_whsec()
    mod = _load_receiver_module(
        {
            "STRIPE_WEBHOOK_SECRET": secret,
            "STRIPE_EVENTS_LOG": temp_events_log,
            "ALLOW_UNSIGNED_DEV": None,
            "STRIPE_WEBHOOK_BIND_HOST": "127.0.0.1",
        }
    )
    mod.EVENTS_LOG_PATH = Path(temp_events_log)
    with TestClient(mod.app) as client:
        yield client, secret, mod


@pytest.fixture
def client_unsigned_dev(temp_events_log: str):
    mod = _load_receiver_module(
        {
            "STRIPE_WEBHOOK_SECRET": "",
            "ALLOW_UNSIGNED_DEV": "1",
            "STRIPE_WEBHOOK_BIND_HOST": "127.0.0.1",
            "STRIPE_EVENTS_LOG": temp_events_log,
        }
    )
    mod.EVENTS_LOG_PATH = Path(temp_events_log)
    with TestClient(mod.app, client=("127.0.0.1", 50000)) as client:
        yield client, mod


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


def test_bad_signature_returns_400(client_signed):
    client, _secret, _mod = client_signed
    event = _make_test_event()
    payload = json.dumps(event).encode("utf-8")
    resp = client.post(
        "/webhook",
        content=payload,
        headers={
            "Content-Type": "application/json",
            "Stripe-Signature": "t=1234567890,v1=deadbeef",
        },
    )
    assert resp.status_code == 400


def test_missing_signature_header_returns_400(client_signed):
    client, _secret, _mod = client_signed
    event = _make_test_event()
    resp = client.post("/webhook", json=event)
    assert resp.status_code == 400


def test_stale_timestamp_returns_400(client_signed):
    client, secret, mod = client_signed
    mod.WEBHOOK_TOLERANCE_SECONDS = 300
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


def test_unset_secret_returns_503_on_webhook(client_unsigned_dev):
    client, _mod = client_unsigned_dev
    event = _make_test_event()
    resp = client.post("/webhook", json=event)
    assert resp.status_code == 503
    assert "not configured" in resp.json()["detail"].lower()


def test_unset_secret_refuses_startup_without_allow_unsigned_dev():
    mod = _load_receiver_module(
        {
            "STRIPE_WEBHOOK_SECRET": "",
            "ALLOW_UNSIGNED_DEV": None,
            "STRIPE_WEBHOOK_BIND_HOST": "127.0.0.1",
        }
    )
    with pytest.raises(RuntimeError):
        mod.resolve_webhook_mode()


def test_allow_unsigned_dev_only_on_loopback(temp_events_log: str):
    mod = _load_receiver_module(
        {
            "STRIPE_WEBHOOK_SECRET": "",
            "ALLOW_UNSIGNED_DEV": "1",
            "STRIPE_WEBHOOK_BIND_HOST": "0.0.0.0",
            "STRIPE_EVENTS_LOG": temp_events_log,
        }
    )
    with pytest.raises(RuntimeError):
        mod.resolve_webhook_mode()


def test_unsigned_dev_health_and_dev_bypass(client_unsigned_dev, temp_events_log: str):
    client, _mod = client_unsigned_dev
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["mode"] == "unsigned_dev"

    event = _make_test_event("checkout.session.completed")
    resp = client.post("/webhook/dev", json=event)
    assert resp.status_code == 200
    record = json.loads(
        Path(temp_events_log).read_text(encoding="utf-8").strip().splitlines()[-1]
    )
    assert record["mode"] == "dev-bypass"
    assert record["verified"] is False


def test_dev_bypass_unavailable_in_signed_mode(client_signed):
    client, _secret, _mod = client_signed
    event = _make_test_event()
    resp = client.post("/webhook/dev", json=event)
    assert resp.status_code == 503


def test_webhook_dev_rejects_non_loopback_client(client_unsigned_dev):
    _client, mod = client_unsigned_dev
    event = _make_test_event()
    remote = TestClient(mod.app, client=("203.0.113.50", 54321))
    with remote:
        resp = remote.post("/webhook/dev", json=event)
    assert resp.status_code == 403


def test_webhook_dev_allows_loopback_client(client_unsigned_dev, temp_events_log: str):
    client, _mod = client_unsigned_dev
    event = _make_test_event("payment_intent.succeeded")
    resp = client.post("/webhook/dev", json=event)
    assert resp.status_code == 200
    assert resp.json()["mode"] == "dev-bypass"


def test_is_loopback_client_host_matches_127_slash_8_and_ipv6():
    mod = _load_receiver_module(
        {
            "STRIPE_WEBHOOK_SECRET": "whsec_test",
            "STRIPE_WEBHOOK_BIND_HOST": "127.0.0.1",
        }
    )
    assert mod.is_loopback_client_host("127.0.0.1")
    assert mod.is_loopback_client_host("127.255.0.1")
    assert mod.is_loopback_client_host("::1")
    assert not mod.is_loopback_client_host("203.0.113.1")
    assert not mod.is_loopback_client_host("10.0.0.1")


def test_assert_startup_exits_when_misconfigured():
    mod = _load_receiver_module(
        {
            "STRIPE_WEBHOOK_SECRET": "",
            "ALLOW_UNSIGNED_DEV": None,
            "STRIPE_WEBHOOK_BIND_HOST": "127.0.0.1",
        }
    )
    with patch.object(mod.sys, "exit") as mock_exit:
        mod.assert_startup_configuration()
        mock_exit.assert_called_once_with(1)