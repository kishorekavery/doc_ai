#!/bin/bash

# Function to kill child processes on exit
cleanup() {
    echo "Shutting down services..."
    kill $(jobs -p)
}
trap cleanup EXIT

# Activate virtual environment if it exists
if [ -d ".venv" ]; then
    echo "Activating virtual environment..."
    source .venv/bin/activate
fi

# Add current directory to PYTHONPATH
# Add current directory to PYTHONPATH
export PYTHONPATH=$PYTHONPATH:.

# Disable OTLP Metrics and Logs completely - Phoenix only accepts traces, not metrics
export OTEL_METRICS_EXPORTER=none
export OTEL_LOGS_EXPORTER=none

# Redirect any default OTLP exporters to Phoenix (port 6006)
export OTEL_EXPORTER_OTLP_ENDPOINT="http://maintverse.com:6006"
export OTEL_EXPORTER_OTLP_TRACES_ENDPOINT="http://maintverse.com:6006/v1/traces"

# Start Backend
echo "Starting FastAPI Backend on port 8001..."
python -m uvicorn src.web.api:app --reload --port 8001 &

# Wait a moment for backend to initialize
sleep 2

# Start Frontend
echo "Starting Streamlit Frontend..."
python -m streamlit run src/web/ui.py


# # Wait a moment for frontend to initialize
# sleep 2

# # Start Log Viewer
# echo "Starting Log Viewer..."
# streamlit run src/config/log_ui.py --server.port 8502


