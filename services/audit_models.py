"""
Audit and Reconciliation Models & Hashing Utilities
===================================================
Defines Pydantic v2 schemas and cryptographic Merkle hashing utilities
for state changes and immutable audit logging.
"""
from typing import Dict, Any, Optional
import hashlib
import json
import time
import uuid
from pydantic import BaseModel, Field


def canonical_merkle_hash(data: Any) -> str:
    """
    Computes a deterministic SHA-256 Merkle hash from arbitrary JSON-serializable data.
    Ensures key sorting, compact delimiters, and consistent encoding.
    """
    if isinstance(data, BaseModel):
        data_dict = data.model_dump(mode="json")
    elif isinstance(data, dict):
        data_dict = data
    else:
        data_dict = {"data": data}
        
    canonical_json = json.dumps(
        data_dict,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        default=str
    )
    return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()


class StateChangeEvent(BaseModel):
    """Event schema representing an ingested state change on the ReflexBus."""
    resource_id: str = Field(..., description="Unique identifier of the resource or service")
    new_status: str = Field(..., description="New operational or state status")
    changed_by: str = Field(default="system", description="Agent, service, or user triggering the change")
    timestamp: float = Field(default_factory=time.time, description="Unix timestamp of the event")
    payload: Dict[str, Any] = Field(default_factory=dict, description="Detailed event payload and context")
    trace_id: Optional[str] = Field(default_factory=lambda: str(uuid.uuid4()), description="Trace identifier")


class AuditRecord(BaseModel):
    """Immutable audit record persisted into BigQuery dr_state.audit_logs."""
    audit_id: str = Field(default_factory=lambda: str(uuid.uuid4()), description="Unique audit record UUID")
    resource_id: str
    new_status: str
    changed_by: str
    timestamp: float
    payload_hash: str = Field(..., description="Canonical SHA-256 Merkle hash of the event")
    event_data: Dict[str, Any] = Field(..., description="Full original state change event")
    inserted_at: float = Field(default_factory=time.time, description="Timestamp record was inserted into audit log")


class ContextUpdateEvent(BaseModel):
    """Lightweight broadcast event emitted to the Context Map update topic."""
    topic: str = "context.map.update"
    resource_id: str
    new_status: str
    timestamp: float = Field(default_factory=time.time)
    audit_id: str
