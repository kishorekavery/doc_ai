# Document Retriever — RAG Service

[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.116-005571?style=flat&logo=fastapi)](https://fastapi.tiangolo.com/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.46-FF4B4B?style=flat&logo=Streamlit&logoColor=white)](https://streamlit.io/)
[![PostgreSQL + pgvector](https://img.shields.io/badge/PostgreSQL-pgvector-316192?style=flat&logo=postgresql&logoColor=white)](https://github.com/pgvector/pgvector)
[![AWS Bedrock](https://img.shields.io/badge/AWS-Bedrock-FF9900?style=flat&logo=amazonaws)](https://aws.amazon.com/bedrock/)
[![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o-412991?style=flat&logo=openai)](https://openai.com/)

A production-ready **Retrieval-Augmented Generation (RAG)** service that powers intelligent Q&A over enterprise technical documents. It serves as the query/retrieval half of the `document_intelligent` system — the complementary `document_indexer` service handles ingestion and indexing.

---

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [Architecture](#architecture)
- [Two-Stage Retrieval Pipeline](#two-stage-retrieval-pipeline)
- [Project Structure](#project-structure)
- [Technology Stack](#technology-stack)
- [Configuration & Environment Variables](#configuration--environment-variables)
- [Getting Started](#getting-started)
  - [Docker (Recommended)](#docker-recommended)
  - [Local Development](#local-development)
- [API Reference](#api-reference)
- [Prompt System](#prompt-system)
- [Observability](#observability)
- [Database Schema](#database-schema)

---

## Overview

The `document_retriever` service receives natural-language questions, retrieves semantically relevant context from a `pgvector`-backed PostgreSQL database, and generates streaming answers via OpenAI GPT-4o — enriched with table data and document images where applicable.

It is designed for **industrial maintenance & troubleshooting** use cases (MaintWiz AI Assistant), but the architecture is domain-agnostic and configurable via YAML prompts.

---

## Key Features

| Feature                     | Details                                                                                                                    |
| --------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| **Two-Stage Vector Search** | First searches a `pdf_sections` index, then fetches child chunks — improving precision by narrowing scope before retrieval |
| **Multimodal Answers**      | Sends retrieved images (stored as S3 URIs) alongside text to GPT-4o Vision for richer responses                            |
| **Streaming SSE**           | Token-by-token streaming via FastAPI `StreamingResponse` and `requests.iter_lines()` in the UI                             |
| **Intent Classification**   | LLM-based fallback that classifies queries as `domain` or `non_domain` when no vector results are found                    |
| **Conversational Memory**   | Per-session `ChatMemory` with query rewriting to handle follow-up questions in context                                     |
| **YAML Prompt Registry**    | All system/user prompts are version-controlled in `prompts.yml` — swap templates without code changes                      |
| **Full Observability**      | OpenTelemetry traces exported to Arize Phoenix; every span is annotated with inputs, outputs, latency, and chunk counts    |
| **Dual LLM Support**        | OpenAI (chat + embeddings) and AWS Bedrock Titan (embeddings) + Llama (streaming text) — switchable at runtime             |

---

## Architecture

```mermaid
graph TD
    User["User"] -->|Browser| UI["Streamlit UI\n(port 8501)"]
    UI -->|POST /query| API["FastAPI API\n(port 8001)"]

    subgraph "Chat Pipeline (chat/service.py)"
        API --> ChatSvc["process_query()"]
        ChatSvc -->|Rewrite query| Mem["ChatMemory\n(per session)"]
        ChatSvc -->|Retrieve context| Retriever["search_and_unpack_results()"]
        ChatSvc -->|No results?| Intent["Intent Classification\n(LLM)"]
        ChatSvc -->|Build prompt| PF["PromptFactory\n(prompts.yml)"]
        ChatSvc -->|Stream answer| LLM["LLMService\nopenai_stream()"]
    end

    subgraph "Retriever (retriever/service.py)"
        Retriever -->|Stage 1: section search| PGSections["pdf_sections table\n(pgvector)"]
        Retriever -->|Stage 2: chunk fetch| PGChunks["knowledge_base_document\n(pgvector)"]
    end

    subgraph "LLM Service (llm/llm_service.py)"
        LLM -->|Text + images| OpenAI["OpenAI GPT-4o\n(vision + streaming)"]
        LLM -->|Embeddings| Bedrock["AWS Bedrock\nTitan Embed v2"]
    end

    subgraph "Observability"
        ChatSvc -->|OTel spans| Phoenix["Arize Phoenix\n(port 6006)"]
        Retriever --> Phoenix
        LLM --> Phoenix
    end

    API -->|Save conversation| Mem
    Images["S3 Image Store"] -->|Download on-demand| ChatSvc
```

---

## Two-Stage Retrieval Pipeline

The retriever uses a **hierarchical search** strategy to improve answer quality:

```
Query → AWS Titan Embedding
          │
          ▼
   Stage 1: pdf_sections
   (cosine similarity > 0.2, TOP_K = 4)
          │
          ├── Results found → extract unique section_ids
          │                         │
          │                         ▼
          │              Stage 2: fetch all child chunks
          │              WHERE section_id = ANY(section_ids)
          │
          └── No results → fallback to direct chunk search
                           on knowledge_base_document
                           (cosine similarity > 0.2, TOP_K = 4)
```

**Why two stages?**

- Section-level embeddings capture the _topic/context_ of a document segment
- Child chunks capture the _exact detail_ — this two-step approach combines broad semantic matching with precise content retrieval without relying solely on chunk-level similarity

---

## Project Structure

```
document_retriever/
├── src/
│   ├── config/
│   │   ├── __init__.py          # Exports all settings
│   │   ├── settings.py          # Environment-driven config (DB, AWS, OpenAI, LLM params)
│   │   ├── log.py               # Structured logger factory
│   │   ├── prompts.yml          # System/user prompt templates (versioned)
│   │   └── db_queries.yml       # SQL query templates for retrieval
│   │
│   ├── services/
│   │   ├── chat/
│   │   │   ├── service.py       # Core RAG pipeline: retrieve → build prompt → stream
│   │   │   └── utils.py         # S3 client helper, image download utilities
│   │   │
│   │   ├── retriever/
│   │   │   └── service.py       # Two-stage pgvector search + result unpacking
│   │   │
│   │   └── llm/
│   │       ├── llm_service.py   # Unified LLM service (OpenAI + AWS Bedrock)
│   │       └── prompt_factory.py # PromptTemplate builder + IntentClassification parser
│   │
│   ├── db/
│   │   └── postgres.py          # asyncpg connection factory (multi-database)
│   │
│   ├── utils/
│   │   ├── prompt_registry.py   # Registry wrapper over prompts.yml
│   │   ├── yaml_loader.py       # Simple YAML file loader
│   │   ├── guardrails/          # (Experimental) input/output guardrails
│   │   └── experimental_memory/
│   │       └── chat_memory.py   # Session-scoped conversational memory
│   │
│   └── web/
│       ├── api.py               # FastAPI app: POST /query, GET /health, GET /get-log
│       └── ui.py                # Streamlit chatbot UI
│
├── tests/                       # Pytest test suite
├── Dockerfile                   # Single image — CMD overridden per service in compose
├── start_api.sh                 # Entrypoint: uvicorn src.web.api:app --port 8001
├── start_ui.sh                  # Entrypoint: streamlit run src/web/ui.py --port 8501
├── run.sh                       # Local dev runner (uv)
├── pyproject.toml               # Project dependencies (uv-managed)
└── .env.example                 # Environment variable template
```

---

## Technology Stack

| Layer                 | Technology                                                             |
| --------------------- | ---------------------------------------------------------------------- |
| **API Framework**     | FastAPI 0.116 + Uvicorn 0.35                                           |
| **UI**                | Streamlit 1.46                                                         |
| **LLM (Chat)**        | OpenAI GPT-4o via `langchain-openai`                                   |
| **LLM (Alt)**         | AWS Bedrock — Meta Llama 3.2 90B Instruct                              |
| **Embeddings**        | AWS Bedrock Titan Embed Text v2 (primary) / OpenAI (fallback)          |
| **Vector DB**         | PostgreSQL 15+ with `pgvector` extension                               |
| **Async DB Driver**   | `asyncpg` 0.30                                                         |
| **Prompt Management** | LangChain `PromptTemplate` + custom YAML registry                      |
| **Observability**     | Arize Phoenix + OpenTelemetry + `openinference-instrumentation-openai` |
| **Image Processing**  | S3 URI → local download → PIL resize → base64 for GPT-4o Vision        |
| **Containerization**  | Docker + Docker Compose, `uv` for dependency management                |
| **Runtime**           | Python 3.12                                                            |

---

## Configuration & Environment Variables

Copy `.env.example` to `.env` and fill in all values:

```bash
cp .env.example .env
```

| Variable                | Description                      | Default                              |
| ----------------------- | -------------------------------- | ------------------------------------ |
| `DB_USERNAME`           | PostgreSQL username              | —                                    |
| `DB_PASSWORD`           | PostgreSQL password              | —                                    |
| `DB_HOST`               | PostgreSQL host                  | —                                    |
| `DB_PORT`               | PostgreSQL port                  | `5432`                               |
| `DB_NAME`               | Default database name            | —                                    |
| `AWS_REGION`            | AWS region for Bedrock           | `us-east-1`                          |
| `AWS_ACCESS_KEY_ID`     | AWS access key                   | —                                    |
| `AWS_SECRET_ACCESS_KEY` | AWS secret key                   | —                                    |
| `AWS_S3_REGION`         | S3 bucket region                 | `ap-south-1`                         |
| `OPENAI_API_KEY`        | OpenAI API key                   | —                                    |
| `MODEL_NAME`            | OpenAI model for chat            | e.g. `gpt-4o`                        |
| `MAX_TOKENS`            | Max output tokens                | `2048`                               |
| `TEMPERATURE`           | LLM temperature                  | `1.0`                                |
| `EMBEDDING_MODEL_NAME`  | Embedding model name             | `titan-embed-text-v2`                |
| `AWS_EMBEDDING_MODEL`   | Full Bedrock model ID            | `amazon.titan-embed-text-v2:0`       |
| `LLAMA_MODEL`           | Bedrock Llama model ID           | `us.meta.llama3-2-90b-instruct-v1:0` |
| `API_URL`               | Backend URL for Streamlit UI     | `http://localhost:8001/query`        |
| `COLLECTOR_API_KEY`     | Arize Phoenix API key (optional) | —                                    |

> **Note:** `AWS_ACCESS_KEY` and `AWS_SECRET_KEY` are accepted as aliases for `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`.

---

## Getting Started

### Docker (Recommended)

The service shares a single Docker image with the `document_indexer` — the `CMD` is overridden per service in `docker-compose.yml`:

```bash
# From the root document_intelligent/ directory
docker-compose up --build
```

This starts:

- **API** on `http://localhost:8001`
- **UI** on `http://localhost:8501`
- **Phoenix** on `http://localhost:6006`
- **PostgreSQL** (with pgvector) on `localhost:5432`

### Local Development

**1. Install `uv` and sync dependencies:**

```bash
pip install uv
uv sync
```

**2. Configure environment:**

```bash
cp .env.example .env
# Fill in all required values
```

**3. Start API and UI:**

```bash
chmod +x run.sh
./run.sh
```

Or start each separately:

```bash
# API (port 8001)
bash start_api.sh

# UI (port 8501) — in a separate terminal
bash start_ui.sh
```

**4. Run tests:**

```bash
uv run pytest tests/
```

---

## API Reference

### `POST /query`

Streams a RAG-generated answer as plain text (SSE-compatible).

**Request body:**

```json
{
  "user_input": "What causes high vibration on the centrifugal pump?",
  "doc_names": ["pump_manual_v3.pdf", "maintenance_guide.pdf"],
  "database_name": "apollo",
  "prompt_type": "troubleshooting",
  "chat_history": [
    { "role": "user", "content": "What is a centrifugal pump?" },
    {
      "role": "assistant",
      "content": "A centrifugal pump is a mechanical device designed to move a fluid by means of the transfer of rotational energy..."
    }
  ]
}
```

| Field           | Type           | Required | Description                                                 |
| --------------- | -------------- | -------- | ----------------------------------------------------------- |
| `user_input`    | `string`       | ✅       | The user's question                                         |
| `doc_names`     | `List[string]` | ✅       | Document filter — only retrieve chunks from these files     |
| `database_name` | `string`       | ✅       | Target PostgreSQL database (multi-tenant)                   |
| `prompt_type`   | `string`       | ✅       | Prompt template to use: `"document"` or `"troubleshooting"` |
| `chat_history`  | `List[dict]`   | ❌       | Past conversation history messages: `[{"role": "user"       | "assistant", "content": "..."}]` |

**Response:** `text/plain` stream — chunks of the generated answer.

---

### `GET /health`

```json
{ "status": "ok" }
```

---

### `GET /get-log`

Returns the `logs/app.log` file for debugging.

---

## Prompt System

All prompts are defined in `src/config/prompts.yml` and loaded at startup. Active versions are controlled by the `active:` block:

```yaml
active:
  document: v1
  troubleshooting: v1
  query_rephrase: v1
  intent_classification: v1
```

### Available Templates

| Template                | Tag                 | Description                                                                       |
| ----------------------- | ------------------- | --------------------------------------------------------------------------------- |
| `document`              | `"document"`        | General Q&A from document content, strict citation, ≤100 words                    |
| `troubleshooting`       | `"troubleshooting"` | Industrial fault diagnosis — lists causes or remedial actions based on query type |
| `intent_classification` | internal            | Classifies query as `domain` / `non_domain` when no retrieval results found       |
| `query_rephrase`        | internal            | Rewrites ambiguous queries into structured maintenance questions                  |

**To add a new prompt version**, add a `v2:` block under the relevant template key and bump the `active:` version — no code changes required.

---

## Observability

The system uses **OpenTelemetry** with **Arize Phoenix** for full chain-of-thought tracing.

**Trace spans created per request:**

```
chat_chain (CHAIN)
├── retrieval (RETRIEVER)
│   ├── retriever.query_embedding
│   ├── retriever.time_taken
│   └── retriever.vector_results
└── llm_generation (LLM)
    ├── SpanAttributes.INPUT_VALUE
    └── SpanAttributes.OUTPUT_VALUE
```

Access the Phoenix UI at `http://localhost:6006` (or your configured `COLLECTOR_ENDPOINT`) to inspect:

- Retrieval similarity scores and chunk counts
- Query rewriting and intent classification decisions
- LLM input/output tokens
- End-to-end latency per component

---

## Database Schema

The retriever queries two tables in the `ai` schema:

### `ai.pdf_sections`

Stores section-level embeddings for Stage 1 search.

| Column       | Type     | Description                                |
| ------------ | -------- | ------------------------------------------ |
| `id`         | `uuid`   | Primary key                                |
| `section_id` | `text`   | Section identifier (links to child chunks) |
| `doc_id`     | `uuid`   | Parent document ID                         |
| `metadata`   | `jsonb`  | Section metadata                           |
| `embedding`  | `vector` | Section-level embedding                    |

### `ai.knowledge_base_document`

Stores individual chunk-level data for Stage 2 retrieval.

| Column           | Type     | Description                                             |
| ---------------- | -------- | ------------------------------------------------------- |
| `doc_id`         | `uuid`   | Parent document ID                                      |
| `doc_name`       | `text`   | Original filename (used for filtering)                  |
| `text`           | `text`   | Chunk text content                                      |
| `image_path`     | `text[]` | S3 URIs of associated images                            |
| `page_number`    | `int`    | Source page                                             |
| `chunk_number`   | `int`    | Chunk sequence number                                   |
| `content_type`   | `text`   | `"text"` or `"table"`                                   |
| `section_id`     | `text`   | Links to `pdf_sections.section_id`                      |
| `topic_keywords` | `jsonb`  | JSON array of topic labels                              |
| `json_table`     | `jsonb`  | Structured table data (rendered as Markdown in context) |
| `embedding`      | `vector` | Chunk-level embedding                                   |

**Similarity threshold:** Cosine similarity `> 0.2` (i.e., `1 - (embedding <=> query_vector) > 0.2`)  
**Top-K results:** `TOP_K = 4` (configurable in `settings.py`)

---

## License

Created and maintained by **MaintWiz**. All rights reserved.
