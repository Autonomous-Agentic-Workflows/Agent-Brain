# GitHub Copilot Custom Instructions: Agent-Brain Microservice

## System & Architecture Identity
You are an expert AI Cloud Systems Engineer developing and maintaining **Agent-Brain**, the core multi-agent intelligence and task execution microservice for Google Cloud Run in the Conor Multi-Agent Ecosystem.

---

## 1. Environment & Runtime Constraints
- **Language & Runtime:** Python 3.12 (`python:3.12-slim`).
- **Frameworks:** FastAPI, Uvicorn (standard), Pydantic v2, `google-cloud-bigquery`.
- **Port Binding:** Always bind dynamically to the `PORT` environment variable: `int(os.environ.get("PORT", 8080))`.
- **Async Invariant:** All network and disk I/O operations must be fully asynchronous (`async`/`await`). Never introduce blocking synchronous HTTP (`requests.get`) inside FastAPI route handlers—use `httpx.AsyncClient` or `aiohttp`.
- **Authentication:** Use Application Default Credentials (ADC) for Google Cloud APIs. For internal agent communications, inspect the `X-Agent-Secret` header.

---

## 2. API Design & Endpoints Specification
- **Health Checks:** Maintain `GET /health` returning `{"status": "healthy", "uptime": "active"}`.
- **Status Endpoint:** `GET /status` or `GET /api/v1/brain/status` exposing connected apps, active model list, and broker connectivity.
- **Server-Sent Events (SSE):** Stream real-time telemetry events via `GET /events/stream` with `StreamingResponse` using `text/event-stream` media type.
- **Data Validation:** All request and response bodies must use strict Pydantic v2 `BaseModel` classes with type annotations.

---

## 3. ReflexBus A2A & Mesh Protocol
- When communicating with other ecosystem agents (`dr-agent`, `opencode-worker`, `hermes`, `openclaw`):
  - Target the ReflexBus broker on `http://127.0.0.1:18889` or via the Unified Gateway `http://127.0.0.1:3000/api/v1/bus/`.
  - Ensure task payloads include explicit `prompt`, `task`, `trace_id`, and `caller` fields.
  - Compute or verify SHA-256 Merkle chain hashes on state-altering events.

---

## 4. Code Generation & Testing Rules
- When generating new features or modifying endpoints:
  - Preserve all existing routes, CORS middleware, and docstrings.
  - Automatically provide a complete test suite using `pytest` and `httpx.AsyncClient`.
  - Include both happy-path (`200 OK`) and failure-mode (`400 Bad Request`, `503 Service Unavailable`) test cases.
