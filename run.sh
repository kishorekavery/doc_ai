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
export PYTHONPATH=$PYTHONPATH:.

# Start Backend
echo "Starting FastAPI Backend on port 8001..."
uvicorn doc_ai.web.api:app --reload --port 8001 &

# Wait a moment for backend to initialize
sleep 2

# Start Frontend
echo "Starting Streamlit Frontend..."
streamlit run doc_ai/web/ui.py
