#!/bin/bash

# Function to kill child processes on exit
cleanup() {
    echo "Shutting down services..."
    kill $(jobs -p)
}
trap cleanup EXIT

# Disable OTLP Metrics and Logs completely - Phoenix only accepts traces, not metrics
export OTEL_METRICS_EXPORTER=none
export OTEL_LOGS_EXPORTER=none

# Redirect any default OTLP exporters to Phoenix (port 6006)
export OTEL_EXPORTER_OTLP_ENDPOINT="http://localhost:6006"
export OTEL_EXPORTER_OTLP_TRACES_ENDPOINT="http://localhost:6006/v1/traces"

# # Start Phoenix
# echo "Starting Phoenix server on port 6006..."
# uv run python -m phoenix.server.main serve --port 6006 --host 0.0.0.0 &

# # Wait for Phoenix to initialize
# sleep 3

# Start Backend
echo "Starting FastAPI Backend on port 8001..."
uv run uvicorn src.web.api:app --reload --port 8001 &

# Wait a moment for backend to initialize
sleep 2

# Start Frontend
echo "Starting Streamlit Frontend..."
uv run streamlit run src/web/ui.py


# # Wait a moment for frontend to initialize
# sleep 2

# # Start Log Viewer
# echo "Starting Log Viewer..."
# streamlit run src/config/log_ui.py --server.port 8502


