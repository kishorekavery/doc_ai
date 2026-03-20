# ─────────────────────────────────────────────
# doc_retriever  —  shared image for API (8001) and UI (8501)
# CMD is overridden per-service in docker-compose:
#   api:  bash start_api.sh
#   ui:   bash start_ui.sh
# ─────────────────────────────────────────────
FROM python:3.12-slim

WORKDIR /app

# ── 1. System dependencies (OCR, PDF, OpenCV) ───────────────────────────────
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgl1 \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# ── 2. Trust corporate proxy CA (maintwiz.org) ──────────────────────────────
# Only needed when building behind an intercepting proxy (e.g. on the EC2).
# When building locally on Mac with direct internet, leave these commented out.
# COPY maintwiz-ca.crt /usr/local/share/ca-certificates/maintwiz-ca.crt
# RUN update-ca-certificates

# ── 3. Install uv ────────────────────────────────────────────────────────────
RUN pip install --no-cache-dir uv

# ── 4. Install Python dependencies via uv ───────────────────────────────────
COPY pyproject.toml uv.lock ./
ENV UV_HTTP_TIMEOUT=300
RUN uv sync --frozen


# ── 6. Copy application source ───────────────────────────────────────────────
COPY . .

# ── 7. Make startup scripts executable ───────────────────────────────────────
RUN chmod +x start_api.sh start_ui.sh

# ── 8. Runtime environment ───────────────────────────────────────────────────
# No default CMD — docker-compose overrides per service:
#   api: command: bash start_api.sh
#   ui:  command: bash start_ui.sh

EXPOSE 8001 8501