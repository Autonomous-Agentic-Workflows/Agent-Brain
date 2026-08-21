    FROM python:3.12-slim

    WORKDIR /app

    ENV PYTHONDONTWRITEBYTECODE=1 \
        PYTHONUNBUFFERED=1 \
        PORT=8080

    RUN apt-get update && apt-get install -y --no-install-
  recommends \
        curl \
        ca-certificates \
        && rm -rf /var/lib/apt/lists/*

    COPY requirements.txt* ./
    RUN if [ -f requirements.txt ]; then pip install --no-
  cache-dir -r requirements.txt; else pip install --no-cache-
  dir fastapi uvicorn google-cloud-bigquery; fi

    COPY . .

    EXPOSE 8080

    CMD exec python3 -c "import os; from uvicorn import run;
  run('main:app', host='0.0.0.0', port=int(os.environ.
  get('PORT', 8080)))"
