"""
Unit Tests for AuditService and Merkle Hashing
=============================================
"""
import pytest
import asyncio
from unittest.mock import MagicMock, patch
import sys
import os

# Ensure Agent-Brain root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from services.audit_models import StateChangeEvent, AuditRecord, ContextUpdateEvent, canonical_merkle_hash
from services.audit_service import AuditService


def test_canonical_merkle_hash_determinism():
    """Verify that different dictionary key orderings produce identical SHA-256 Merkle hashes."""
    dict_a = {"service": "klarity", "status": "reconciled", "code": 200}
    dict_b = {"status": "reconciled", "code": 200, "service": "klarity"}
    
    hash_a = canonical_merkle_hash(dict_a)
    hash_b = canonical_merkle_hash(dict_b)
    
    assert hash_a == hash_b
    assert len(hash_a) == 64


def test_state_change_event_to_audit_record():
    """Verify transformation of StateChangeEvent to AuditRecord."""
    service = AuditService()
    event = StateChangeEvent(
        resource_id="enterprise-app",
        new_status="online",
        changed_by="dr-agent",
        payload={"region": "us-central1", "active_revision": "00005-zhd"}
    )
    
    record = service.process_event(event)
    
    assert record.resource_id == "enterprise-app"
    assert record.new_status == "online"
    assert record.changed_by == "dr-agent"
    assert len(record.payload_hash) == 64
    assert record.event_data["resource_id"] == "enterprise-app"


def test_persist_to_bigquery_success():
    """Verify successful asynchronous insertion to BigQuery."""
    async def run_test():
        service = AuditService(project_id="master-recovery-hub-2026")
        mock_bq = MagicMock()
        mock_bq.insert_rows_json.return_value = []  # No errors
        service._bq_client = mock_bq

        event = StateChangeEvent(
            resource_id="culina",
            new_status="healthy",
            changed_by="orchestrator"
        )
        record = service.process_event(event)
        
        result = await service.persist_to_bigquery(record)
        
        assert result is True
        assert mock_bq.insert_rows_json.called
        assert len(service._in_memory_buffer) == 0

    asyncio.run(run_test())


def test_persist_to_bigquery_fallback_buffer():
    """Verify fallback buffer on persistent BigQuery failure."""
    async def run_test():
        service = AuditService(project_id="master-recovery-hub-2026")
        mock_bq = MagicMock()
        mock_bq.insert_rows_json.side_effect = Exception("BigQuery Connection Timeout")
        service._bq_client = mock_bq

        event = StateChangeEvent(
            resource_id="contractoros",
            new_status="degraded",
            changed_by="health-probe"
        )
        record = service.process_event(event)
        
        result = await service.persist_to_bigquery(record, max_retries=2)
        
        assert result is False
        assert len(service._in_memory_buffer) == 1
        assert service._in_memory_buffer[0]["resource_id"] == "contractoros"

    asyncio.run(run_test())


def test_emit_context_update():
    """Verify context map update event is properly constructed."""
    async def run_test():
        service = AuditService()
        record = AuditRecord(
            resource_id="flowbuilder",
            new_status="reconciled",
            changed_by="auditor",
            timestamp=1787280000.0,
            payload_hash="a" * 64,
            event_data={"foo": "bar"}
        )
        
        with patch("httpx.AsyncClient.post") as mock_post:
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_post.return_value = mock_resp
            
            emitted = await service.emit_context_update(record)
            assert emitted is True

    asyncio.run(run_test())


def test_end_to_end_handle_state_change():
    """Verify complete pipeline execution: ingest -> hash -> persist -> emit."""
    async def run_test():
        service = AuditService(project_id="master-recovery-hub-2026")
        mock_bq = MagicMock()
        mock_bq.insert_rows_json.return_value = []
        service._bq_client = mock_bq

        event = StateChangeEvent(
            resource_id="dr-agent",
            new_status="reconciled",
            changed_by="swarm-orchestrator",
            payload={"action": "service_recovery", "status_code": 200}
        )

        with patch("httpx.AsyncClient.post") as mock_post:
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_post.return_value = mock_resp

            record = await service.handle_state_change(event)

            assert record.resource_id == "dr-agent"
            assert record.new_status == "reconciled"
            assert len(record.payload_hash) == 64
            assert mock_bq.insert_rows_json.called

    asyncio.run(run_test())
