"""Canonical unified-brain ingestion, context, and storage service."""
from __future__ import annotations

import asyncio
import json
import os
import tempfile
from collections import OrderedDict
from pathlib import Path
from typing import Any, AsyncIterator

from .audit_models import StateChangeEvent, canonical_merkle_hash
from .audit_service import AuditService
from .brain_models import BrainEvent, BrainEventRecord, BrainStorageStatus


class BrainStorageUnavailable(RuntimeError):
    """Raised when an event cannot be persisted to any configured storage."""


class BrainService:
    def __init__(
        self,
        audit_service: AuditService | None = None,
        context_log_path: Path | str | None = None,
        seed_path: Path | str | None = None,
    ) -> None:
        self.audit_service = audit_service or AuditService()
        default_log = Path(tempfile.gettempdir()) / "agent-brain" / "context-events.jsonl"
        self.context_log_path = Path(
            context_log_path
            or os.environ.get("BRAIN_CONTEXT_LOG_PATH", str(default_log))
        )
        repository_root = Path(__file__).resolve().parents[1]
        self.seed_path = Path(
            seed_path
            or os.environ.get(
                "BRAIN_SEED_PATH",
                str(repository_root / "context" / "unified-brain-seed.json"),
            )
        )
        self._records: OrderedDict[str, BrainEventRecord] = OrderedDict()
        self._dedupe_index: dict[str, str] = {}
        self._subscribers: set[asyncio.Queue[str]] = set()
        self._lock = asyncio.Lock()
        self._initialized = False
        self._storage_degraded = False

    async def initialize(self) -> None:
        if self._initialized:
            return
        async with self._lock:
            if self._initialized:
                return
            await asyncio.to_thread(self._load_existing_records)
            self._initialized = True

    def _load_existing_records(self) -> None:
        raw_records: list[dict[str, Any]] = []
        for path in (self.seed_path, self.context_log_path):
            if not path.is_file():
                continue
            try:
                if path == self.seed_path:
                    payload = json.loads(path.read_text(encoding="utf-8-sig"))
                    raw_records.extend(payload if isinstance(payload, list) else payload["records"])
                else:
                    raw_records.extend(
                        json.loads(line)
                        for line in path.read_text(encoding="utf-8-sig").splitlines()
                        if line.strip()
                    )
            except (OSError, UnicodeError, json.JSONDecodeError, KeyError, TypeError) as exc:
                self._storage_degraded = True
                raise BrainStorageUnavailable(f"Could not load brain context from {path}: {exc}") from exc

        for raw in raw_records:
            if "record_hash" in raw:
                record = BrainEventRecord.model_validate(raw)
            else:
                event = BrainEvent.model_validate(raw)
                record = self._build_record(event)
            existing_id = self._dedupe_index.get(record.dedupe_key)
            if existing_id is None:
                self._records[record.event_id] = record
                self._dedupe_index[record.dedupe_key] = record.event_id

    def _build_record(self, event: BrainEvent) -> BrainEventRecord:
        previous_hash = next(reversed(self._records.values())).record_hash if self._records else None
        payload = event.model_dump(mode="json")
        payload["sequence"] = len(self._records) + 1
        payload["previous_hash"] = previous_hash
        record_hash = canonical_merkle_hash(payload)
        return BrainEventRecord(**payload, record_hash=record_hash)

    async def _append_local(self, record: BrainEventRecord) -> None:
        def append() -> None:
            self.context_log_path.parent.mkdir(parents=True, exist_ok=True)
            with self.context_log_path.open("a", encoding="utf-8") as handle:
                handle.write(record.model_dump_json() + "\n")

        await asyncio.to_thread(append)

    async def ingest(self, event: BrainEvent) -> tuple[BrainEventRecord, bool]:
        await self.initialize()
        async with self._lock:
            existing_id = self._dedupe_index.get(event.dedupe_key)
            if existing_id is not None:
                return self._records[existing_id], True

            record = self._build_record(event)
            try:
                await self._append_local(record)
            except OSError as exc:
                self._storage_degraded = True
                raise BrainStorageUnavailable(f"Local context storage failed: {exc}") from exc

            self._records[record.event_id] = record
            self._dedupe_index[record.dedupe_key] = record.event_id

        await self._persist_audit(record)

        await self._publish(record)
        return record, False

    async def _persist_audit(self, record: BrainEventRecord) -> bool:
        event = StateChangeEvent(
            resource_id=record.owner,
            new_status=record.event_type,
            changed_by=record.caller,
            timestamp=record.observed_at.timestamp(),
            payload={
                "event_id": record.event_id,
                "sequence": record.sequence,
                "source": record.source,
                "source_type": record.source_type,
                "confidence": record.confidence,
                "dedupe_key": record.dedupe_key,
                "provenance": record.provenance,
                "payload": record.payload,
                "record_hash": record.record_hash,
                "previous_hash": record.previous_hash,
            },
            trace_id=record.trace_id,
        )
        audit_record = self.audit_service.process_event(event)
        persisted = await self.audit_service.persist_to_bigquery(audit_record, max_retries=1)
        if os.environ.get("BRAIN_EMIT_BUS_UPDATES", "").lower() in {"1", "true", "yes"}:
            await self.audit_service.emit_context_update(audit_record)
        return persisted

    async def context(
        self,
        source: str | None = None,
        owner: str | None = None,
        event_type: str | None = None,
    ) -> list[BrainEventRecord]:
        await self.initialize()
        records = list(self._records.values())
        if source:
            records = [record for record in records if record.source == source]
        if owner:
            records = [record for record in records if record.owner == owner]
        if event_type:
            records = [record for record in records if record.event_type == event_type]
        return records

    async def get(self, event_id: str) -> BrainEventRecord | None:
        await self.initialize()
        return self._records.get(event_id)

    async def storage_status(self) -> BrainStorageStatus:
        await self.initialize()
        degraded = self._storage_degraded or self.audit_service.buffered_record_count > 0
        return BrainStorageStatus(
            mode="degraded" if degraded else "durable-local+bigquery-audit",
            local_file_enabled=True,
            bigquery_table=self.audit_service.table_ref,
            buffered_audit_records=self.audit_service.buffered_record_count,
            connected_sources=sorted({record.source for record in self._records.values()}),
        )

    async def _publish(self, record: BrainEventRecord) -> None:
        message = record.model_dump_json()
        for queue in tuple(self._subscribers):
            try:
                queue.put_nowait(message)
            except asyncio.QueueFull:
                queue.get_nowait()
                queue.put_nowait(message)

    async def stream(self) -> AsyncIterator[str]:
        queue: asyncio.Queue[str] = asyncio.Queue(maxsize=256)
        self._subscribers.add(queue)
        try:
            while True:
                try:
                    message = await asyncio.wait_for(queue.get(), timeout=15)
                    yield f"data: {message}\n\n"
                except TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            self._subscribers.discard(queue)
