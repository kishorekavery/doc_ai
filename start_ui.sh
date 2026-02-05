#!/bin/bash

# Add current directory to PYTHONPATH
export PYTHONPATH=$PYTHONPATH:.

# Load environment variables from .env if it exists
if [ -f .env ]; then
    echo "Loading environment variables from .env"
    export $(grep -v '^#' .env | xargs)
fi

echo "Starting Streamlit Frontend on port 8501..."
uv run streamlit run src/web/ui.py \
  --server.port 8501 \
  --server.address 0.0.0.0 \
  --server.baseUrlPath=/ui
