import os
from dotenv import load_dotenv

load_dotenv()


# Database Connection Details
DB_USERNAME = os.getenv("DB_USERNAME")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")
DB_NAME = os.getenv("DB_NAME")

# AWS Configurations
AWS_REGION = os.getenv("AWS_REGION")
AWS_ACCESS_KEY=os.getenv("AWS_ACCESS_KEY_ID") or os.getenv("AWS_ACCESS_KEY")
AWS_SECRET_KEY=os.getenv("AWS_SECRET_ACCESS_KEY") or os.getenv("AWS_SECRET_KEY")
AWS_S3_REGION = os.getenv("AWS_S3_REGION")

#Model Configurations
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
MODEL_NAME = os.getenv("MODEL_NAME")
MAX_TOKENS = int(os.getenv("MAX_TOKENS", "2048"))
TEMPERATURE = float(os.getenv("TEMPERATURE", "1"))# temperature for gpt-5 default 1

#Embedding Model
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL_NAME", "titan-embed-text-v2")
AWS_EMBEDDING_MODEL = os.getenv("AWS_EMBEDDING_MODEL", "amazon.titan-embed-text-v2:0")

# LLM MODELS
LLAMA_MODEL = os.getenv("LLAMA_MODEL", "us.meta.llama3-2-90b-instruct-v1:0")
CHATGPT_MODEL = os.getenv("CHATGPT_MODEL")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5")


COLLECTOR_PROJECT_NAME = "async-mw-doc"
COLLECTOR_ENDPOINT = os.getenv("COLLECTOR_ENDPOINT", "http://localhost:6006/v1/traces")
COLLECTOR_ENDPOINT_LOCAL = "http://localhost:6006/v1/traces"
COLLECTOR_API_KEY = os.getenv("COLLECTOR_API_KEY")
API_URL = os.getenv("API_URL", "http://localhost:8001/query")

TOP_K = 10
RERANK_ENABLED = os.getenv("RERANK_ENABLED", "true").lower() == "true"
RERANK_MODEL = os.getenv("RERANK_MODEL", "BAAI/bge-reranker-base")

# #DB Configurations
# TABLE_NAME = "knowledge_base_document"
# SCHEMA = "ai"
TABLE_NAME = "knowledge_base"
SCHEMA = "ai"

# Error Codes
ERROR_CODES = {
    "ERR_AUTH_FAIL": {"message": "Authentication Failed", "code": 401},
    "ERR_NOT_FOUND": {"message": "Resource Not Found", "code": 404},
    "ERR_DB_CONN": {"message": "Database Connection Failed", "code": 503},
    "ERR_S3_ACCESS": {"message": "S3 Access Failed", "code": 502},
    "ERR_OPENAI_API": {"message": "OpenAI API Error", "code": 502},
    "ERR_QUERY_PROCESS": {"message": "Query Processing Error", "code": 422},
    "ERR_INTERNAL": {"message": "Internal Server Error", "code": 500}
}