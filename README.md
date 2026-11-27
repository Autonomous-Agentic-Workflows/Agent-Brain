# Agent-Brain

FastAPI service for **208 Fence and Gate**. It exposes a health check and a fence-quote endpoint, can write lead records to a local log file, and can post a short alert to a local OpenClaw-style event URL. Supporting modules cover audit records, a Stripe webhook receiver, and a shared context map.

The previous root README was only an AI Studio banner and did not describe the code in this repository.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --host 127.0.0.1 --port 8080
```

Or run the same app the Dockerfile uses:

```bash
python -c "import os, uvicorn; uvicorn.run('main:app', host='127.0.0.1', port=int(os.environ.get('PORT', 8080)))"
```

Then open `http://127.0.0.1:8080/health` or the interactive docs at `http://127.0.0.1:8080/docs`.

The Docker image listens on `0.0.0.0:8080` and starts uvicorn against `main:app`. Prefer binding to localhost when you run it on a workstation.

```bash
docker build -t agent-brain .
docker run --rm -p 8080:8080 --env-file .env agent-brain
```

## Configuration

Set these in the environment. Do not commit values, and do not rely on any hardcoded defaults that may exist in source.

| Name | Purpose |
| --- | --- |
| `PORT` | Listen port for the Docker / uvicorn entrypoint. Defaults to `8080`. |
| `STRIPE_ACCOUNT_ID` | Stripe account identifier used in quote responses. |
| `OPENCLAW_URL` | Base URL for the optional lead-alert POST (`/events` is appended). |
| `TELEGRAM_CHAT_ID` | Chat id included in the optional alert payload. |
| `LEADS_LOG_PATH` | Path to the JSONL lead log written after a quote is created. |

Additional Stripe webhook settings are documented in [docs/stripe-webhook-setup.md](docs/stripe-webhook-setup.md) and `services/stripe_webhook_receiver.py`. Use environment variables or a local uncommitted file for secrets such as webhook signing keys.

## Usage

The quote API is documented in [docs/api.md](docs/api.md). A minimal local call:

```bash
curl -s http://127.0.0.1:8080/health

curl -s -X POST http://127.0.0.1:8080/quote/fence \
  -H 'Content-Type: application/json' \
  -d '{"linear_feet": 100, "fence_type": "cedar_privacy", "walk_gates": 1, "drive_gates": 0}'
```

Supported `fence_type` values in `main.py` are `cedar_privacy`, `cedar_good_neighbor`, `chain_link`, `vinyl_privacy`, and `ornamental_iron`.

## Project layout

```
main.py                         FastAPI app: `/`, `/health`, `/quote/fence`
requirements.txt                Python dependencies
Dockerfile                      Python 3.12 image, port 8080
services/                       Audit service, Stripe webhook receiver, Kepler watch helper
context/                        Shared context map and related schema/seed files
docs/                           API notes and Stripe webhook setup
tests/                          pytest modules for audit, context map, and webhook
```

## Contributing and testing

```bash
pip install -r requirements.txt pytest
pytest tests/
```

Open a pull request against `main`. Do not commit API keys, webhook secrets, account identifiers, or personal file paths. Do not commit `__pycache__`, log files, or machine-specific data files.
