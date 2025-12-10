# MaintWiz AI Assistant

An intelligent document retrieval and troubleshooting assistant powered by RAG (Retrieval-Augmented Generation). This application allows users to query PDF documents and retrieve relevant information using advanced LLMs (AWS Bedrock, OpenAI) and vector search.

## Features

- **Document Retrieval (RAG)**: Query specific PDF documents stored in AWS S3.
- **Hybrid Search**: Combines vector similarity search with keyword search for accurate results.
- **Multi-LLM Support**: Integrates with AWS Bedrock (Titan, Llama) and OpenAI (GPT-4o) models.
- **Intent Classification**: Automatically detects user intent to route queries appropriately.
- **Observability**: real-time tracing and evaluation using Phoenix (OpenTelemetry).
- **Interactive UI**: User-friendly chat interface built with Streamlit.
- **API Backend**: Robust FastAPI backend for handling queries and serving logs.

## Project Structure

- **`main.py`**: FastAPI backend server exposing the `/query` endpoint.
- **`ui.py`**: Streamlit frontend application.
- **`retriver/`**: Core logic for RAG, vector search, and query processing.
  - `chat_v2.py`: Main chat pipeline handling intent classification, specific retrieval, and generation.
- **`llm_inv/`**: Connectors for AWS Bedrock, OpenAI, and other model invocations.
- **`config/`**: Configuration settings and environment variable management.
- **`logs/`**: Application logs.

## Prerequisites

- Python 3.10+
- AWS Credentials (for Bedrock and S3)
- OpenAI API Key
- PostgreSQL with `pgvector` extension (for vector database)

## Installation

1. **Clone the repository:**
   ```bash
   git clone <repository_url>
   cd Document_retriver
   ```

2. **Create and activate a virtual environment:**
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

3. **Install dependencies:**
   Using `uv` (recommended) or `pip`:
   ```bash
   uv pip install -r requirements.txt
   # OR
   pip install -r requirements.txt
   ```

4. **Environment Configuration:**
   Create a `.env` file in the root directory (refer to `.env.example`):
   ```ini
   AWS_REGION=us-east-1
   AWS_ACCESS_KEY=your_aws_access_key
   AWS_SECRET_KEY=your_aws_secret_key
   AWS_S3_REGION=ap-south-1
   
   DB_USERNAME=postgres
   DB_PASSWORD=password
   DB_HOST=localhost
   DB_PORT=5432
   DB_NAME=apollo
   
   OPENAI_API_KEY=sk-proj-...
   
   MODEL_NAME=gpt-4o
   # ... other configurations
   ```

## Usage

### 1. Start the Backend API
Run the FastAPI server using Uvicorn. The UI expects it to be running on port `8001`.
```bash
uvicorn main:app --host 0.0.0.0 --port 8001 --reload
```

### 2. Start the Frontend UI
In a separate terminal, launch the Streamlit app:
```bash
streamlit run ui.py
```

### 3. Start Phoenix Tracing (Optional)
To visualize traces and debug the RAG pipeline:
```bash
python -m phoenix.server.main_server serve
```

## How it Works

1. **Select Documents**: Use the sidebar in the Streamlit UI to select PDFs from the connected S3 bucket.
2. **Ask Questions**: Type your query in the chat input.
3. **Processing**:
   - The query is sent to the FastAPI backend.
   - The system classifies the intent.
   - If it's a domain query, it retrieves relevant chunks from the selected documents using vector search.
   - It generates a response using the configured LLM, citing specific document chunks and pages.
4. **View Logs**: You can view application logs directly from the sidebar.

## detailed logs
The application logs are stored in `logs/app.log`.
