# Document Retriever / RAG System Documentation

## 1. Project Overview
This project is a scalable, **Retrieval-Augmented Generation (RAG)** system designed to ingest technical documents (PDFs), index their content (text and images), and provide an intelligent chat interface for users to query this knowledge base.

It leverages modern LLMs (OpenAI GPT-4o, etc.), vector databases (Postgres/pgvector), and comprehensive observability (Arize Phoenix / OpenTelemetry) to ensure reliability and performance.

## 2. Architecture & Design
The system is built on a **Microservices-ready** architecture using **FastAPI** for the backend and **Streamlit** for the frontend, containerized with **Docker**.

### High-Level Architecture
```mermaid
graph TD
    User[User] -->|Interacts| UI[Streamlit UI]
    UI -->|API Requests| API[FastAPI Backend]
    API -->|Orchestrates| ChatService[Chat Service]
    
    subgraph "Core Logic"
        ChatService -->|1. Classify Intent| LLM[LLM Service (OpenAI)]
        ChatService -->|2. Retrieve Context| Retriever[Retriever Service]
        Retriever -->|Vector Search| DB[(Vector DB - Postgres)]
        ChatService -->|3. Generate Answer| LLM
    end

    subgraph "Observability"
        ChatService -->|Traces| Phoenix[Arize Phoenix / OTel]
        Retriever -->|Traces| Phoenix
        LLM -->|Traces| Phoenix
    end

    subgraph "Ingestion (Offline/Async)"
        Docs[PDF Documents] --> Parser[Docling / EasyOCR]
        Parser --> Chunker[Text/Image Chunker]
        Chunker --> Embedder[Embedding Model]
        Embedder --> DB
    end
```

### Key Components
1.  **Frontend (`src/web/ui.py`)**: A Streamlit-based user interface for selecting documents, databases, and chatting.
2.  **Backend API (`src/web/api.py`)**: A FastAPI server that exposes endpoints for querying the RAG pipeline. Supports streaming responses.
3.  **Chat Service (`src/features/chat`)**: Orchestrates the query flow:
    *   **Intent Classification**: Determines if the query requires retrieval or is general conversation.
    *   **Retrieval**: Fetches relevant text and images from the vector database.
    *   **Generation**: Synthesizes the final answer using the LLM.
4.  **Retriever Service (`src/features/retriever`)**: Handles vector similarity search and result unpacking.
5.  **LLM Service (`src/features/llm`)**: specialized wrapper for LLM interactions (OpenAI, etc.).
6.  **Observability**: Integrated with **OpenTelemetry** and **Arize Phoenix** for end-to-end tracing of requests, latency analysis, and error tracking.

## 3. Technology Stack

| Component | Technology | Description |
| :--- | :--- | :--- |
| **Language** | Python 3.12 | Core programming language. |
| **Web Framework** | FastAPI | High-performance, async API framework. |
| **Frontend** | Streamlit | Rapid UI development for data apps. |
| **LLM** | OpenAI (GPT-4o) | Primary language model for reasoning and generation. |
| **Embeddings** | Sentence Transformers / AWS Titan | For generating vector embeddings of text. |
| **Vector DB** | Postgres (pgvector) / SQLite | Stores embeddings for efficient similarity search. |
| **OCR / Parsing** | Docling, EasyOCR, PDFMiner | Extracts text and images from PDFs. |
| **Observability** | Arize Phoenix, OpenTelemetry | Tracing, evaluating, and visualising LLM execution. |
| **Containerization** | Docker | Ensures consistent deployment environments. |
| **Package Manager** | uv | Fast Python package installer and resolver. |

## 4. Scalability & Performance Specs

To maintain scalability as the project grows:

### 1. Asynchronous Design
*   **FastAPI & Asyncpg**: The backend uses `async/await` patterns preventing blocking operations during I/O (database queries, LLM API calls).
*   **Streaming**: Responses are streamed to the client (token by token) to minimize Time-Time-First-Token (TTFT) and improve perceived latency.

### 2. Modular Architecture
*   The codebase is structured into feature-based modules (`chat`, `retriever`, `llm`).
*   New features can be added without modifying the core pipeline.
*   The "Ingestion" pipeline is separate from the "Query" pipeline, allowing them to scale independently.

### 3. Database & Vector Search
*   **pgvector** allows scaling vector search within a robust, production-grade Postgres database.
*   Efficient indexing strategies (IVFFlat/HNSW) can be applied for large-scale datasets.

### 4. Containerization
*   **Dockerized**: The application is defined in `Dockerfile` and `docker-compose.yml`, making it easy to deploy on Kubernetes or ECS.
*   **Slim Images**: Uses `python:3.12-slim` to keep image sizes small and deployment fast.

### 5. Observability (Critical for Scale)
*   **Arize Phoenix** integration provides visibility into *every* step of the chain.
*   Tracing helps identify bottlenecks (e.g., slow retrieval vs. slow LLM) as the user base grows.
*   Error logging via `src/config/log.py` ensures issues are captured.

## 5. API Specifications

### `POST /query`
Executes a RAG query against the knowledge base.

**Request Body:**
```json
{
  "user_input": "How do I reset the pressure valve?",
  "doc_names": ["manual_v1.pdf"],
  "database_name": "apollo",
  "tag": "troubleshooting"
}
```

**Response:**
*   Returns a **Server-Sent Events (SSE)** stream of text chunks.
*   Content-Type: `text/plain` (chunked).

## 6. Configuration
Configuration calls are managed in `src/config/settings.py` via Environment Variables (`.env`).

| Variable | Description | Default |
| :--- | :--- | :--- |
| `DB_HOST` | Database Hostname | - |
| `OPENAI_API_KEY` | OpenAI API Key | - |
| `COLLECTOR_ENDPOINT` | Phoenix/OTel Collector URL | `http://localhost:6006/v1/traces` |
| `MODEL_NAME` | LLM Model Name | `gpt-4o` |

## 7. Setup & Installation

### Prerequisites
*   Docker & Docker Compose
*   Python 3.12+ (if running locally)
*   Postgres with pgvector extension

### Running with Docker
```bash
docker-compose up --build
```

### Running Locally
1.  **Install dependencies using uv:**
    ```bash
    pip install uv
    uv sync
    ```
2.  **Set up Environment:**
    Copy `.env.example` to `.env` and fill in credentials.
3.  **Run the Application:**
    ```bash
    ./run.sh
    ```
    This script typically launches both the backend API and the Streamlit UI.

## 8. Maintenance Guidelines
*   **Dependency Management**: Use `uv add <package>` and `uv sync` to keep `pyproject.toml` and `uv.lock` in sync.
*   **Linting**: Use `ruff` for linting and formatting (implied by dependencies).
*   **Testing**: Add unit tests in `tests/` and run with `pytest`.
*   **Logging**: Always use `logger = get_logger(__name__)` from `src.config.log`.
