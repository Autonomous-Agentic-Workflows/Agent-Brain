"""Typed contracts for the unified Agent-Brain context layer."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


BrainSourceType = Literal[
    "agent",
    "integration",
    "local_screenshot",
    "repository",
    "runtime",
    "storage",
]

SENSITIVE_FIELD_NAMES = {
    "access_token",
    "api_key",
    "authorization",
    "mnemonic",
    "password",
    "private_key",
    "secret",
    "seed_phrase",
    "stripe_webhook_secret",
    "token",
}


def _validate_safe_mapping(value: dict[str, Any], field_name: str) -> dict[str, Any]:
    pending: list[Any] = [value]
    while pending:
        current = pending.pop()
        if isinstance(current, dict):
            for key, nested in current.items():
                if str(key).lower() in SENSITIVE_FIELD_NAMES:
                    raise ValueError(f"{field_name} cannot contain sensitive field '{key}'")
                if isinstance(nested, (dict, list, tuple)):
                    pending.append(nested)
        elif isinstance(current, (list, tuple)):
            pending.extend(current)
    return value


class BrainEvent(BaseModel):
    """Input event accepted from agents, orchestrators, and integrations."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    event_type: str = Field(min_length=1, max_length=200)
    source: str = Field(min_length=1, max_length=200)
    source_type: BrainSourceType
    observed_at: datetime
    owner: str = Field(min_length=1, max_length=300)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    staleable: bool = True
    dedupe_key: str = Field(min_length=1, max_length=500)
    trace_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1, max_length=200)
    caller: str = Field(min_length=1, max_length=200)
    task: str | None = Field(default=None, max_length=1000)
    prompt: str | None = Field(default=None, max_length=100_000)
    provenance: dict[str, Any] = Field(default_factory=dict)
    payload: dict[str, Any] = Field(default_factory=dict)

    @field_validator("provenance")
    @classmethod
    def validate_provenance(cls, value: dict[str, Any]) -> dict[str, Any]:
        return _validate_safe_mapping(value, "provenance")

    @field_validator("payload")
    @classmethod
    def validate_payload(cls, value: dict[str, Any]) -> dict[str, Any]:
        return _validate_safe_mapping(value, "payload")

    @field_validator("observed_at")
    @classmethod
    def validate_observed_at(cls, value: datetime) -> datetime:
        if value.utcoffset() is None:
            raise ValueError("observed_at must include a timezone offset")
        return value


class BrainEventRecord(BrainEvent):
    """Canonical event after deduplication, hashing, and persistence."""

    event_id: str = Field(default_factory=lambda: str(uuid4()))
    ingested_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    sequence: int = Field(ge=1)
    previous_hash: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    record_hash: str = Field(pattern=r"^[0-9a-f]{64}$")


class BrainEventResponse(BaseModel):
    accepted: bool
    duplicate: bool
    record: BrainEventRecord


class BrainContextResponse(BaseModel):
    count: int
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    records: list[BrainEventRecord]


class BrainStorageStatus(BaseModel):
    mode: str
    local_file_enabled: bool
    bigquery_table: str
    buffered_audit_records: int
    connected_sources: list[str]


class BrainStatusResponse(BaseModel):
    status: Literal["healthy", "degraded"]
    records: int
    active_models: list[str]
    connected_apps: list[str]
    broker_connectivity: Literal["optional", "connected", "unavailable"]
    storage: BrainStorageStatus


class HealthResponse(BaseModel):
    status: Literal["healthy"]
    uptime: Literal["active"]
