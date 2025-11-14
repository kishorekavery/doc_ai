## 📄 Document RAG System

A scalable, cloud-native Retrieval-Augmented Generation (RAG) architecture for intelligent, multimodal responses from domain-specific PDFs. Built on AWS, it extracts, embeds, and retrieves text and images, integrating with LLMs for context-aware answers.

----------------------------------------------------------------------------

#### 🚀 Overview
This system enables:
- Semantic search over large PDF corpora
- Multimodal response generation (text + image)
- Scalable indexing and retrieval via AWS-native services

----------------------------------------------------------------------------

#### 🧭 Architecture Summary

graph TD
    A[PDF Documents] --> B[Docling Extraction]
    B --> C[Text Chunking & Image Collage]
    C --> D[Amazon S3 (Images)]
    C --> E[PostgreSQL + pgvector (Metadata + Embeddings)]
    F[Natural Language Query] --> G[Titan Embedding]
    G --> H[pgvector Similarity Search]
    H --> I[Top-k Chunks + Image Paths]
    I --> J[LLM Prompt Construction]
    J --> K[Amazon Bedrock (LLaMA 90B Vision)]
    K --> L[Multimodal Response]

----------------------------------------------------------------------------

#### 📥 Indexing Workflow
- Extraction
- Tool: Docling
- Extracts text and images from PDFs
- Collages all images per page into one composite
- Chunking
- Based on semantic boundaries or token limits
- Storage
- Images → Amazon S3
- Metadata → PostgreSQL with pgvector
- Embedding
- Model: titan-embeddings-004 via Amazon Bedrock
- Stored in pgvector for semantic search

----------------------------------------------------------------------------

#### 🔍 Query & Retrieval
- Input
- Natural language query
- Embedding
- Query embedded using Titan model
- Similarity Search
- Top-k chunks retrieved via pgvector
- Data Fetch
- Text chunks from PostgreSQL
- Image paths from S3

----------------------------------------------------------------------------

#### 🧠 Response Generation
- Prompt Construction
- Concatenate and optionally rerank chunks
- Add domain-specific system prompt
- LLM Interaction
- Model: LLaMA 90B Vision via Amazon Bedrock
- Handles both text and image context
- Output
- Multimodal response with citations
- Domain-aware formatting

----------------------------------------------------------------------------

#### 🛠️ Deployment Notes
- Ensure S3 buckets and PostgreSQL are properly configured with access roles.
- Titan Embeddings and LLaMA 90B Vision require Bedrock model access.
- FastAPI endpoints should handle both indexing and query workflows
