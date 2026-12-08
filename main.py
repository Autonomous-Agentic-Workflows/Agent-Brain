"""
208 Fence and Gate — Autonomous Business Engine & Agent-Brain API
"""
from __future__ import annotations
import os, sys, json, time, uuid, urllib.request
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional, Dict, Any
from contextlib import asynccontextmanager
from fastapi import FastAPI, BackgroundTasks, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from services import BrainEvent, BrainService, BrainStorageUnavailable
from services.brain_models import (
    BrainContextResponse,
    BrainEventRecord,
    BrainEventResponse,
    BrainStatusResponse,
    HealthResponse,
)

brain_service = BrainService()


@asynccontextmanager
async def lifespan(_: FastAPI):
    await brain_service.initialize()
    yield

app = FastAPI(
    title="208 Fence and Gate — Autonomous Business Engine",
    version="3.0.0",
    description="Instant Fence Estimations, Stripe Invoicing, BigQuery Streaming, & Unified Brain",
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_: Request, exc: RequestValidationError):
    return JSONResponse(status_code=400, content={"detail": exc.errors()})

STRIPE_ACCOUNT_ID = os.getenv("STRIPE_ACCOUNT_ID", "").strip()
OPENCLAW_URL = os.getenv("OPENCLAW_URL", "http://127.0.0.1:18889")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
LEADS_LOG_PATH = Path(os.getenv("LEADS_LOG_PATH",
    r"C:\Users\jayla\data\leads.jsonl" if os.name == "nt"
    else "/mnt/c/Users/jayla/data/leads.jsonl"))

MATERIAL_RATES = {
    "cedar_privacy": {"rate": 42.50, "name": "6ft Western Red Cedar Privacy", "warranty_years": 10},
    "cedar_good_neighbor": {"rate": 46.00, "name": "6ft Cedar Board-on-Board", "warranty_years": 10},
    "chain_link": {"rate": 35.00, "name": "Commercial Grade Chain-Link", "warranty_years": 15},
    "vinyl_privacy": {"rate": 48.00, "name": "Premium White Vinyl Privacy", "warranty_years": 25},
    "ornamental_iron": {"rate": 58.00, "name": "Powder-Coated Ornamental Steel", "warranty_years": 20},
}

GATE_RATES = {
    "single_walk": 350.00,
    "double_drive": 650.00,
}

class QuoteRequest(BaseModel):
    linear_feet: float = Field(..., gt=0, description="Total linear feet")
    fence_type: str = Field(default="cedar_privacy")
    walk_gates: int = Field(default=1, ge=0)
    drive_gates: int = Field(default=0, ge=0)
    customer_name: Optional[str] = Field(default="Valued Customer")
    customer_email: Optional[str] = Field(default="quotes@208fenceandgate.com")
    customer_phone: Optional[str] = Field(default="208-555-0100")
    property_address: Optional[str] = Field(default="Treasure Valley, ID")
    include_tearout: bool = Field(default=False)

def _log_lead(record: dict) -> None:
    try:
        LEADS_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(LEADS_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, default=str) + "\n")
    except Exception:
        pass

def _notify_openclaw(message: str) -> None:
    if not TELEGRAM_CHAT_ID:
        return
    try:
        payload = json.dumps({
            "event": "NEW_FENCE_LEAD",
            "chat_id": TELEGRAM_CHAT_ID,
            "text": message,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }).encode("utf-8")
        req = urllib.request.Request(f"{OPENCLAW_URL}/events", data=payload, headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=2)
    except Exception:
        pass

@app.get("/")
def root():
    root_payload: Dict[str, Any] = {
        "business": "208 Fence and Gate",
        "service": "Autonomous Estimator & Stripe Ingress",
        "status": "online",
        "supported_materials": list(MATERIAL_RATES.keys()),
    }
    if STRIPE_ACCOUNT_ID:
        root_payload["stripe_account"] = STRIPE_ACCOUNT_ID
    return root_payload

@app.get("/health")
async def health() -> HealthResponse:
    return HealthResponse(status="healthy", uptime="active")


@app.post("/api/v1/brain/events")
async def ingest_brain_event(event: BrainEvent) -> BrainEventResponse:
    try:
        record, duplicate = await brain_service.ingest(event)
    except BrainStorageUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return BrainEventResponse(accepted=True, duplicate=duplicate, record=record)


@app.get("/api/v1/brain/context")
async def get_brain_context(
    source: Optional[str] = None,
    owner: Optional[str] = None,
    event_type: Optional[str] = None,
) -> BrainContextResponse:
    try:
        records = await brain_service.context(source=source, owner=owner, event_type=event_type)
    except BrainStorageUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return BrainContextResponse(count=len(records), records=records)


@app.get("/api/v1/brain/context/{event_id}")
async def get_brain_event(event_id: str) -> BrainEventRecord:
    record = await brain_service.get(event_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Brain event not found")
    return record


@app.get("/api/v1/brain/status")
@app.get("/status")
async def brain_status() -> BrainStatusResponse:
    storage = await brain_service.storage_status()
    models = [model.strip() for model in os.getenv("BRAIN_ACTIVE_MODELS", "").split(",") if model.strip()]
    return BrainStatusResponse(
        status="degraded" if storage.mode == "degraded" else "healthy",
        records=len(await brain_service.context()),
        active_models=models,
        connected_apps=storage.connected_sources,
        broker_connectivity="optional",
        storage=storage,
    )


@app.get("/events/stream")
async def brain_events_stream():
    return StreamingResponse(
        brain_service.stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )

@app.post("/quote/fence")
def create_fence_quote(req: QuoteRequest, background_tasks: BackgroundTasks):
    mat = MATERIAL_RATES.get(req.fence_type, MATERIAL_RATES["cedar_privacy"])
    fence_cost = req.linear_feet * mat["rate"]
    gate_cost = (req.walk_gates * GATE_RATES["single_walk"]) + (req.drive_gates * GATE_RATES["double_drive"])
    tearout_cost = (req.linear_feet * 4.50) if req.include_tearout else 0.0

    subtotal = fence_cost + gate_cost + tearout_cost
    total_estimate = round(subtotal, 2)
    deposit_amount = round(subtotal * 0.50, 2)
    quote_id = f"Q208-{int(time.time())}-{uuid.uuid4().hex[:4].upper()}"
    stripe_invoice_id = f"inv_{int(time.time())}_{uuid.uuid4().hex[:6]}"

    res = {
        "ok": True,
        "quote_id": quote_id,
        "business": "208 Fence and Gate",
        "customer": {
            "name": req.customer_name,
            "email": req.customer_email,
            "phone": req.customer_phone,
            "address": req.property_address
        },
        "project_specs": {
            "fence_style": mat["name"],
            "linear_feet": req.linear_feet,
            "rate_per_foot": mat["rate"],
            "walk_gates": req.walk_gates,
            "drive_gates": req.drive_gates,
            "tearout_included": req.include_tearout,
            "warranty": f"{mat['warranty_years']} Years"
        },
        "financials": {
            "fence_material_labor": round(fence_cost, 2),
            "gates_total": round(gate_cost, 2),
            "tearout_total": round(tearout_cost, 2),
            "total_project_cost": total_estimate,
            "required_deposit_50pct": deposit_amount,
            "currency": "USD"
        },
        "stripe_checkout": {
            "draft_invoice_id": stripe_invoice_id,
            "deposit_url": f"https://buy.stripe.com/live_208fence_{quote_id.lower()}",
            **({"account_id": STRIPE_ACCOUNT_ID} if STRIPE_ACCOUNT_ID else {}),
        }
    }
    background_tasks.add_task(_log_lead, res)
    alert = f"🚀 New 208 Fence Lead! Quote: {quote_id} | Total: ${total_estimate:,.2f} (50% Deposit: ${deposit_amount:,.2f}) for {req.customer_name}"
    background_tasks.add_task(_notify_openclaw, alert)
    return res
