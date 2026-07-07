import os
from dotenv import load_dotenv


class Settings:
    """Application configuration, loaded once from the environment (.env supported)."""

    ERROR_CODES = {
        "ERR_AUTH_FAIL": {"message": "Authentication Failed", "code": 401},
        "ERR_NOT_FOUND": {"message": "Resource Not Found", "code": 404},
        "ERR_DB_CONN": {"message": "Database Connection Failed", "code": 503},
        "ERR_S3_ACCESS": {"message": "S3 Access Failed", "code": 502},
        "ERR_OPENAI_API": {"message": "OpenAI API Error", "code": 502},
        "ERR_QUERY_PROCESS": {"message": "Query Processing Error", "code": 422},
        "ERR_INTERNAL": {"message": "Internal Server Error", "code": 500},
    }

    def __init__(self) -> None:
        load_dotenv()

        # Database
        self.DB_USERNAME = os.getenv("DB_USERNAME")
        self.DB_PASSWORD = os.getenv("DB_PASSWORD")
        self.DB_HOST = os.getenv("DB_HOST")
        self.DB_PORT = os.getenv("DB_PORT")
        self.DB_NAME = os.getenv("DB_NAME")
        self.TABLE_NAME = "knowledge_base"
        self.SCHEMA = "ai"

        # AWS
        self.AWS_REGION = os.getenv("AWS_REGION")
        self.AWS_ACCESS_KEY = os.getenv("AWS_ACCESS_KEY_ID") or os.getenv("AWS_ACCESS_KEY")
        self.AWS_SECRET_KEY = os.getenv("AWS_SECRET_ACCESS_KEY") or os.getenv("AWS_SECRET_KEY")
        self.AWS_S3_REGION = os.getenv("AWS_S3_REGION")

        # Generation models
        self.OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
        self.MODEL_NAME = os.getenv("MODEL_NAME")
        self.MAX_TOKENS = int(os.getenv("MAX_TOKENS", "2048"))
        self.TEMPERATURE = float(os.getenv("TEMPERATURE", "1"))  # gpt-5 default 1
        self.BEDROCK_MODEL = os.getenv("BEDROCK_MODEL", "us.meta.llama3-2-70b-instruct-v1:0")

        # Specific model overrides
        self.INTENT_CLASS_MODEL = os.getenv("INTENT_CLASS_MODEL","amazon.nova-micro-v1:0")
        self.QUERY_REPHRASE_MODEL = os.getenv("QUERY_REPHRASE_MODEL","amazon.nova-micro-v1:0")
        self.FINAL_CHAT_MODEL = os.getenv("FINAL_CHAT_MODEL","us.meta.llama4-maverick-17b-instruct-v1:0") 
        self.GUARDRAILS_MODEL = os.getenv("GUARDRAILS_MODEL","us.meta.llama4-maverick-17b-instruct-v1:0")

        # Embedding models
        self.EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL_NAME", "titan-embed-text-v2")
        self.AWS_EMBEDDING_MODEL = os.getenv("AWS_EMBEDDING_MODEL", "amazon.titan-embed-text-v2:0")

        # Retrieval
        self.TOP_K = 10
        self.RERANK_ENABLED = os.getenv("RERANK_ENABLED", "true").lower() == "true"
        self.RERANK_MODEL = os.getenv("RERANK_MODEL", "BAAI/bge-reranker-base")

        # Query Rephrase
        self.QUERY_REPHRASE_ENABLED = os.getenv("QUERY_REPHRASE_ENABLED", "false").lower() == "true"

        # Guardrails
        self.GUARDRAILS_ENABLED = os.getenv("GUARDRAILS_ENABLED", "false").lower() == "true"

        # Tracing & service endpoints
        self.COLLECTOR_PROJECT_NAME = "async-mw-doc"
        self.COLLECTOR_ENDPOINT = os.getenv("COLLECTOR_ENDPOINT", "http://localhost:6006/v1/traces")
        self.API_URL = os.getenv("API_URL", "http://localhost:8001/query")


settings = Settings()


def __getattr__(name: str):
    """Expose settings attributes as module-level constants (backward compatibility)."""
    return getattr(settings, name)
    