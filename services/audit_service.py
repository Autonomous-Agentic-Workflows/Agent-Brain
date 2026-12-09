"""
Audit and Reconciliation Service (AuditService)
==============================================
Consumes state change events from ReflexBus, computes deterministic SHA-256
Merkle hashes, persists immutable audit records to BigQuery, and emits real-time
updates to the Context Map.
"""
from typing import Dict, Any, List, Optional
import os
import time
import asyncio
import logging
from google.cloud import bigquery
from google.cloud.exceptions import GoogleCloudError
import httpx

from .audit_models import StateChangeEvent, AuditRecord, ContextUpdateEvent, canonical_merkle_hash

logger = logging.getLogger("agent_brain.audit_service")
logging.basicConfig(level=logging.INFO)


class AuditService:
    def __init__(
        self,
        project_id: Optional[str] = None,
        dataset_id: str = "dr_state",
        table_id: str = "audit_logs",
        broker_url: str = "http://127.0.0.1:18889",
        gateway_url: str = "http://127.0.0.1:3000",
    ):
        self.project_id = project_id or os.environ.get("GOOGLE_CLOUD_PROJECT", "master-recovery-hub-2026")
        self.dataset_id = dataset_id
        self.table_id = table_id
        self.table_ref = f"{self.project_id}.{self.dataset_id}.{self.table_id}"
        self.broker_url = broker_url.rstrip("/")
        self.gateway_url = gateway_url.rstrip("/")
        
        # Initialize BigQuery client safely
        self._bq_client: Optional[bigquery.Client] = None
        self._in_memory_buffer: List[Dict[str, Any]] = []
        self._running = False

    @property
    def bq_client(self) -> Optional[bigquery.Client]:
        if self._bq_client is None:
            try:
                self._bq_client = bigquery.Client(project=self.project_id)
            except Exception as e:
                logger.warning(f"Could not initialize BigQuery client (running in offline/mock fallback): {e}")
        return self._bq_client

    @property
    def buffered_record_count(self) -> int:
        return len(self._in_memory_buffer)

    def process_event(self, event: StateChangeEvent) -> AuditRecord:
        """
        Transforms a StateChangeEvent into an immutable AuditRecord with SHA-256 Merkle hash.
        """
        # Step a: Hash calculation across canonical event payload
        payload_hash = canonical_merkle_hash(event.model_dump(mode="json"))

        # Step b: Construct immutable storage record
        record = AuditRecord(
            resource_id=event.resource_id,
            new_status=event.new_status,
            changed_by=event.changed_by,
            timestamp=event.timestamp,
            payload_hash=payload_hash,
            event_data=event.model_dump(mode="json"),
            inserted_at=time.time(),
        )
        return record

    async def persist_to_bigquery(self, record: AuditRecord, max_retries: int = 3) -> bool:
        """
        Asynchronously writes the structured AuditRecord to BigQuery with exponential backoff.
        Falls back to in-memory buffer on persistent failure.
        """
        rows_to_insert = [
            {
                "audit_id": record.audit_id,
                "resource_id": record.resource_id,
                "new_status": record.new_status,
                "changed_by": record.changed_by,
                "timestamp": record.timestamp,
                "payload_hash": record.payload_hash,
                "event_data": record.event_data,
                "inserted_at": record.inserted_at,
            }
        ]

        client = await asyncio.to_thread(lambda: self.bq_client)
        if client is None:
            logger.warning("BigQuery client unavailable. Buffering audit record in-memory.")
            self._in_memory_buffer.append(rows_to_insert[0])
            return False

        for attempt in range(1, max_retries + 1):
            try:
                # BigQuery insert_rows_json executes in threadpool for async safety
                loop = asyncio.get_running_loop()
                errors = await loop.run_in_executor(
                    None,
                    lambda: client.insert_rows_json(self.table_ref, rows_to_insert)
                )
                if not errors:
                    logger.info(f"AuditRecord {record.audit_id} successfully persisted to {self.table_ref}")
                    return True
                else:
                    logger.error(f"BigQuery insertion errors (Attempt {attempt}/{max_retries}): {errors}")
            except (GoogleCloudError, Exception) as exc:
                logger.error(f"BigQuery API error on attempt {attempt}/{max_retries}: {exc}")

            if attempt < max_retries:
                await asyncio.sleep(2 ** (attempt - 1))

        # Fallback buffer on failure
        logger.warning(f"Failed to persist AuditRecord {record.audit_id} after {max_retries} attempts. Appending to fallback buffer.")
        self._in_memory_buffer.append(rows_to_insert[0])
        return False

    async def emit_context_update(self, record: AuditRecord) -> bool:
        """
        Emits a summarized event to the Context Map update topic on ReflexBus and Gateway.
        """
        update_event = ContextUpdateEvent(
            resource_id=record.resource_id,
            new_status=record.new_status,
            timestamp=record.inserted_at,
            audit_id=record.audit_id,
        )

        endpoints = [
            f"{self.broker_url}/publish",
            f"{self.gateway_url}/api/v1/bus/publish"
        ]

        payload = {
            "topic": "context.map.update",
            "source": "audit-service",
            "timestamp": update_event.timestamp,
            "payload": update_event.model_dump(mode="json"),
            "merkle_hash": record.payload_hash,
        }

        async with httpx.AsyncClient(timeout=3.0) as client:
            for url in endpoints:
                try:
                    res = await client.post(url, json=payload)
                    if res.status_code in (200, 201):
                        logger.info(f"Context Map update emitted successfully via {url}")
                        return True
                except Exception as exc:
                    logger.debug(f"Could not reach {url}: {exc}")

        return False

    async def handle_state_change(self, event: StateChangeEvent) -> AuditRecord:
        """
        High-level pipeline method: processes event, persists to BigQuery, and emits context update.
        """
        record = self.process_event(event)
        await self.persist_to_bigquery(record)
        await self.emit_context_update(record)
        return record
