"""Tests for unified brain ingestion, context, and storage contracts."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import pytest

from main import app
import main
from services.audit_service import AuditService
from services.brain_models import BrainEvent
from services.brain_service import BrainService, BrainStorageUnavailable


def event_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "event_type": "task.completed",
        "source": "JARVIS",
        "source_type": "agent",
        "observed_at": "2026-12-08T20:45:00-07:00",
        "owner": "Autonomous-Agentic-Workflows/JARVIS",
        "confidence": 0.95,
        "staleable": True,
        "dedupe_key": "jarvis:task:42:completed",
        "trace_id": "trace-42",
        "caller": "orchestrator",
        "task": "classify-document",
        "provenance": {"repository": "Autonomous-Agentic-Workflows/JARVIS"},
        "payload": {"status": "completed", "latency_ms": 120},
    }
    payload.update(overrides)
    return payload


def test_seed_records_are_valid_and_semantically_deduplicated() -> None:
    seed_path = Path(__file__).parents[1] / "context" / "unified-brain-seed.json"
    payload = json.loads(seed_path.read_text(encoding="utf-8"))
    records = [BrainEvent.model_validate(record) for record in payload["records"]]

    assert records
    assert len({record.dedupe_key for record in records}) == len(records)
    assert all(record.source_type == "local_screenshot" for record in records)
    assert all(record.staleable for record in records)


def test_brain_service_persists_deduplicates_and_chains(tmp_path: Path) -> None:
    async def run_test() -> None:
        audit = AuditService(project_id="test-project")
        audit.persist_to_bigquery = AsyncMock(return_value=True)
        service = BrainService(
            audit_service=audit,
            context_log_path=tmp_path / "brain.jsonl",
            seed_path=tmp_path / "missing-seed.json",
        )

        first, first_duplicate = await service.ingest(
            BrainEvent.model_validate(event_payload())
        )
        second, second_duplicate = await service.ingest(
            BrainEvent.model_validate(
                event_payload(
                    dedupe_key="jarvis:task:43:completed",
                    trace_id="trace-43",
                )
            )
        )
        duplicate, duplicate_flag = await service.ingest(
            BrainEvent.model_validate(event_payload())
        )

        assert first_duplicate is False
        assert second_duplicate is False
        assert duplicate_flag is True
        assert duplicate.event_id == first.event_id
        assert second.previous_hash == first.record_hash
        assert second.sequence == 2
        assert len((tmp_path / "brain.jsonl").read_text(encoding="utf-8").splitlines()) == 2

    asyncio.run(run_test())


def test_brain_event_rejects_sensitive_storage_fields() -> None:
    with pytest.raises(ValueError, match="sensitive field"):
        BrainEvent.model_validate(
            event_payload(payload={"status": "completed", "api_key": "not-a-real-key"})
        )


def test_brain_endpoints_happy_path_and_bad_request(tmp_path: Path) -> None:
    async def run_test() -> None:
        audit = AuditService(project_id="test-project")
        audit.persist_to_bigquery = AsyncMock(return_value=True)
        service = BrainService(
            audit_service=audit,
            context_log_path=tmp_path / "api-brain.jsonl",
            seed_path=tmp_path / "missing-seed.json",
        )
        original = main.brain_service
        main.brain_service = service
        try:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/brain/events",
                    json=event_payload(),
                )
                duplicate = await client.post(
                    "/api/v1/brain/events",
                    json=event_payload(),
                )
                invalid = await client.post(
                    "/api/v1/brain/events",
                    json=event_payload(confidence=2),
                )
                context = await client.get("/api/v1/brain/context", params={"source": "JARVIS"})
                status = await client.get("/api/v1/brain/status")
                health = await client.get("/health")

            assert response.status_code == 200
            assert response.json()["duplicate"] is False
            assert duplicate.status_code == 200
            assert duplicate.json()["duplicate"] is True
            assert invalid.status_code == 400
            assert context.status_code == 200
            assert context.json()["count"] == 1
            assert status.status_code == 200
            assert status.json()["records"] == 1
            assert health.json() == {"status": "healthy", "uptime": "active"}
        finally:
            main.brain_service = original

    asyncio.run(run_test())


def test_brain_endpoint_returns_503_when_storage_unavailable(tmp_path: Path) -> None:
    async def run_test() -> None:
        service = BrainService(
            context_log_path=tmp_path / "unused.jsonl",
            seed_path=tmp_path / "missing-seed.json",
        )
        service.ingest = AsyncMock(side_effect=BrainStorageUnavailable("storage offline"))
        original = main.brain_service
        main.brain_service = service
        try:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/brain/events",
                    json=event_payload(),
                )
            assert response.status_code == 503
            assert response.json()["detail"] == "storage offline"
        finally:
            main.brain_service = original

    asyncio.run(run_test())
