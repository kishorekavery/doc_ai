from .settings import (
    DB_USERNAME, DB_PASSWORD, DB_HOST, DB_PORT, DB_NAME,
    AWS_REGION, AWS_ACCESS_KEY, AWS_SECRET_KEY, AWS_S3_REGION,
    OPENAI_API_KEY, MODEL_NAME, MAX_TOKENS, TEMPERATURE,
    LLAMA_MODEL, CHATGPT_MODEL, GEMINI_MODEL, EMBEDDING_MODEL, AWS_EMBEDDING_MODEL,
    ERROR_CODES, TOP_K, RERANK_ENABLED, RERANK_MODEL, TABLE_NAME, SCHEMA, API_URL
)

# ---------------- Logger ----------------
from .log import get_logger


# ---------------- Database Config ----------------

DB_CONFIG = {
    "DB_USERNAME": DB_USERNAME,
    "DB_PASSWORD": DB_PASSWORD,
    "DB_HOST": DB_HOST,
    "DB_PORT": DB_PORT,
    "DB_NAME": DB_NAME,
}


# ---------------- AWS Config ----------------

AWS_CONFIG = {
    "AWS_REGION": AWS_REGION,
    "AWS_ACCESS_KEY": AWS_ACCESS_KEY,
    "AWS_SECRET_KEY": AWS_SECRET_KEY,
}


# ---------------- Model Config ----------------
MODEL_CONFIG = {
    "OPENAI_API_KEY": OPENAI_API_KEY,
    "MODEL_NAME": MODEL_NAME,
    "MAX_TOKENS": MAX_TOKENS,
    "TEMPERATURE": TEMPERATURE,
}


# ---------------- Embedding Model Config ----------------

EMBEDDING_MODEL_CONFIG = {
    "EMBEDDING_MODEL": EMBEDDING_MODEL,
    "AWS_EMBEDDING_MODEL": AWS_EMBEDDING_MODEL,
}


# ---------------- LLM Models ----------------

LLM_MODEL_CONFIG = {
    "LLAMA2_MODEL": LLAMA_MODEL,
    "CHATGPT_MODEL": CHATGPT_MODEL,
    "GEMINI_MODEL": GEMINI_MODEL,
}


# ---------------- Public Exports ----------------
__all__ = [
    "get_logger",

    # Database
    "DB_USERNAME", "DB_PASSWORD", "DB_HOST", "DB_PORT", "DB_NAME", "DB_CONFIG", "ERROR_CODES",
    "TABLE_NAME", "SCHEMA",

    # AWS
    "AWS_REGION", "AWS_ACCESS_KEY", "AWS_SECRET_KEY", "AWS_CONFIG", "AWS_S3_REGION",

    # Models
    "OPENAI_API_KEY", "MODEL_NAME", "MAX_TOKENS", "TEMPERATURE", "MODEL_CONFIG",
    "TOP_K", "RERANK_ENABLED", "RERANK_MODEL", "API_URL",

    # Embeddings
    "EMBEDDING_MODEL", "AWS_EMBEDDING_MODEL", "EMBEDDING_MODEL_CONFIG",

    # LLM Models
    "LLAMA2_MODEL", "CHATGPT_MODEL", "GEMINI_MODEL", "LLM_MODEL_CONFIG",
]
