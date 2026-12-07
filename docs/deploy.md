# Deploy — Agent-Brain (business engine)

This repo is the **FastAPI / 208 Fence & Gate** API (quotes, Stripe webhook, audit).  
Agent **memory** SoT lives on Origin `conor-gomes/agent-brain` (Ollama/Groq paths there) — see open pointer PR if present.

## Prerequisites

- Python 3.12+
- Container registry + Cloud Run (or any Docker host)
- Secrets set from `.env.example` **names** (never commit values)

## Local

```bash
pip install -r requirements.txt
cp .env.example .env   # fill only the names you need; leave others commented out
uvicorn main:app --host 0.0.0.0 --port 8080 --env-file .env
curl -s http://127.0.0.1:8080/health
```

Webhook receiver (separate process — not served by `main:app`):

```bash
uvicorn services.stripe_webhook_receiver:app --host 127.0.0.1 --port 18892 --env-file .env
```

## Docker / Cloud Run

The root `Dockerfile` starts **only** `main:app` (estimator API). Cloud Run `--source .` uses that Dockerfile when present; the root `Procfile` is for platforms that honor process types (e.g. Heroku-style), not for Cloud Run source deploys.

```bash
docker build -t agent-brain .
# Prefer a bind-mounted or GCS-backed LEADS_LOG_PATH; container FS is ephemeral (--rm / Cloud Run).
docker run --rm -p 8080:8080 --env-file .env agent-brain
```

Cloud Run example for the **API** service (project/region are yours). Do **not** set `PORT` via `--set-env-vars` — Cloud Run injects it; `--port 8080` is enough:

```bash
gcloud run deploy agent-brain \
  --source . \
  --region us-central1 \
  --port 8080 \
  --no-allow-unauthenticated
```

### Stripe webhook (separate service)

`main:app` has no `/webhook` route. Deploy the receiver as its own Cloud Run/service (or run it locally with Stripe CLI forward), for example by overriding the container command:

```bash
gcloud run deploy agent-brain-webhook \
  --image <same-image-as-api> \
  --region us-central1 \
  --port 18892 \
  --command python3 \
  --args "-m,uvicorn,services.stripe_webhook_receiver:app,--host,0.0.0.0,--port,18892" \
  --no-allow-unauthenticated
```

Set `STRIPE_WEBHOOK_SECRET` (and related Stripe vars) on that webhook service before go-live.

### Lead log persistence

`LEADS_LOG_PATH` defaults to a host path that is **not** durable on Cloud Run / `docker run --rm`. For production, point it at a mounted volume or replace file logging with BigQuery/GCS (out of scope for this stub). Omit `LEADS_LOG_PATH` from `.env` unless you intentionally set a writable path.

## Health (API service)

- `GET /` — service overview  
- `GET /health` — liveness JSON  

## Rollback

Redeploy the previous Cloud Run revision / previous container image tag for each service (API and webhook). Keep `STRIPE_WEBHOOK_SECRET` unchanged unless rotating intentionally.
