FROM python:3.12-slim

WORKDIR /app

# Install system dependencies for OCR and PDF processing
RUN apt-get update && apt-get install -y \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgl1 \
    && rm -rf /var/lib/apt/lists/*

# Install uv
RUN pip install --no-cache-dir uv

# Copy dependency files and install
COPY pyproject.toml uv.lock ./
ENV UV_HTTP_TIMEOUT=300
RUN uv sync --frozen

# Copy project files
COPY . .

# Set permissions for startup scripts
RUN chmod +x start_api.sh start_ui.sh

# Expose ports
EXPOSE 8001 8501

# No default CMD - overridden by docker-compose for specific services
