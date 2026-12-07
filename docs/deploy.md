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
cp .env.example .env   # fill names you need
uvicorn main:app --host 0.0.0.0 --port 8080
curl -s http://127.0.0.1:8080/health
```

Webhook (optional):

```bash
uvicorn services.stripe_webhook_receiver:app --host 127.0.0.1 --port 18892
```

## Docker / Cloud Run

```bash
docker build -t agent-brain .
docker run --rm -p 8080:8080 --env-file .env agent-brain
```

Cloud Run example (project/region are yours):

```bash
gcloud run deploy agent-brain \
  --source . \
  --region us-central1 \
  --port 8080 \
  --set-env-vars PORT=8080 \
  --no-allow-unauthenticated
```

Set `STRIPE_WEBHOOK_SECRET` (and related Stripe vars) in the Cloud Run / host secret store before go-live. Process types also listed in root `Procfile`.

## Health

- `GET /` — service overview  
- `GET /health` — liveness JSON  

## Rollback

Redeploy the previous Cloud Run revision / previous container image tag. Keep `STRIPE_WEBHOOK_SECRET` unchanged unless rotating intentionally.
