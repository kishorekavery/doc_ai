#!/bin/bash

# Disable OTLP Metrics and Logs completely
export OTEL_METRICS_EXPORTER=none
export OTEL_LOGS_EXPORTER=none

# Add current directory to PYTHONPATH
export PYTHONPATH=$PYTHONPATH:.

# Load environment variables from .env if it exists
if [ -f .env ]; then
    echo "Loading environment variables from .env"
    export $(grep -v '^#' .env | xargs)
fi

echo "Starting FastAPI Backend on port 8001..."
uv run uvicorn src.web.api:app --host 0.0.0.0 --port 8001 --reload
