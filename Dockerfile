# Use official Python image
FROM python:3.12-slim

# Set working directory
WORKDIR /app

# Copy all files
COPY . /app

# Install dependencies
RUN pip install --upgrade pip
RUN pip install -r requirements.lock

# Expose ports for FastAPI (8001) and Streamlit (8501)
EXPOSE 8001 8501

# Run both FastAPI and Streamlit together
CMD ["bash", "-c", "uvicorn main:app --host 0.0.0.0 --port 8001 --reload & streamlit run ui.py --server.port 8501 --server.address 0.0.0.0 --server.baseUrlPath=/ui"]
