web: uvicorn main:app --host 0.0.0.0 --port ${PORT:-8080}
webhook: uvicorn services.stripe_webhook_receiver:app --host 0.0.0.0 --port 18892
