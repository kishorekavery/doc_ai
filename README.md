# Document Retriever / RAG System

[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=flat&logo=fastapi)](https://fastapi.tiangolo.com/)
[![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=flat&logo=Streamlit&logoColor=white)](https://streamlit.io/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-316192?style=flat&logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A scalable, production-ready **Retrieval-Augmented Generation (RAG)** system designed to ingest, index, and query technical documents (PDFs) with support for both text and image context.

---

## 🚀 Key Features

- **Multimodal RAG**: Retrieves both text and image chunks for a richer context.
- **Intent Classification**: Automatically determines if a query requires database retrieval or general AI conversation.
- **Async API**: Built with **FastAPI** for high performance and token-by-token streaming.
- **User Interface**: Interactive **Streamlit** dashboard for easy document selection and chatting.
- **Observability**: End-to-end tracing and evaluation using **Arize Phoenix** and **OpenTelemetry**.
- **Advanced Parsing**: Utilizes **Docling**, **EasyOCR**, and **PDFMiner** for robust document ingestion.
- **Scalable Storage**: Uses **Postgres** with `pgvector` for efficient vector similarity search.

---

## 🏗️ Architecture

```mermaid
graph TD
    User[User] -->|Interacts| UI[Streamlit UI]
    UI -->|API Requests| API[FastAPI Backend]
    API -->|Orchestrates| ChatService[Chat Service]

    subgraph CoreLogic["Core Logic"]
        ChatService -->|1. Classify Intent| LLM[LLM Service OpenAI]
        ChatService -->|2. Retrieve Context| Retriever[Retriever Service]
        Retriever -->|Vector Search| DB[(Vector DB - Postgres)]
        ChatService -->|3. Generate Answer| LLM
    end

    subgraph Observability["Observability"]
        ChatService -->|Traces| Phoenix[Arize Phoenix / OTel]
        Retriever -->|Traces| Phoenix
        LLM -->|Traces| Phoenix
    end

    subgraph Ingestion["Ingestion Async"]
        Docs[PDF Documents] --> Parser[Docling / EasyOCR]
        Parser --> Chunker[Text/Image Chunker]
        Chunker --> Embedder[Embedding Model]
        Embedder --> DB
    end
```

---

## 🛠️ Technology Stack

- **Backend**: FastAPI, Uvicorn, Asyncpg
- **Frontend**: Streamlit
- **LLM / Embeddings**: OpenAI (GPT-4o), AWS Titan / Sentence Transformers
- **Database**: PostgreSQL + pgvector
- **Ingestion**: Docling, EasyOCR, PDFMiner
- **Observability**: Arize Phoenix, OpenTelemetry
- **Environment**: Docker, Docker Compose, `uv`

---

## 🚦 Getting Started

### Prerequisites

- [Docker](https://www.docker.com/) & [Docker Compose](https://docs.docker.com/compose/)
- **OR** Python 3.12+ and [uv](https://github.com/astral-sh/uv)

### Deployment with Docker

The easiest way to get started is using Docker Compose:

```bash
docker-compose up --build
```

### Local Development Setup

1. **Install Dependencies**:
   ```bash
   pip install uv
   uv sync
   ```

2. **Configure Environment**:
   Copy the example environment file and fill in your API keys (OpenAI, AWS, etc.):
   ```bash
   cp .env.example .env
   ```

3. **Run the Application**:
   Use the provided startup script:
   ```bash
   chmod +x run.sh
   ./run.sh
   ```

---

## 📡 API Overview

### Query Endpoint
`POST /query`

**Payload:**
```json
{
  "user_input": "What are the safety requirements for the pressure valve?",
  "doc_names": ["manual_v2.pdf"],
  "database_name": "technical_docs",
  "tag": "maintenance"
}
```

**Response:**
Server-Sent Events (SSE) stream of the generated answer.

---

## 📊 Observability

Detailed traces and evaluation metrics are available through **Arize Phoenix**. When the system is running, access the Phoenix UI (usually at `http://localhost:6006`) to inspect:
- Chain-of-thought steps
- Latency per component
- Retrieval similarity scores
- Input/Output token usage

---

## 📂 Project Structure

- `src/web/`: FastAPI API and Streamlit UI.
- `src/services/`: Core business logic (chat, retriever, llm).
- `src/db/`: Database connection and schema management.
- `src/config/`: Configuration settings and logging setup.
- `src/utils/`: Shared utilities (S3 client, YAML loaders).
- `scripts/`: Ingestion and utility scripts.

---

## 📜 License

Created by **MaintWiz**. All rights reserved.
