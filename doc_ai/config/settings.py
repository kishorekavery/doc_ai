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
AWS_ACCESS_KEY=os.getenv("AWS_ACCESS_KEY")
AWS_SECRET_KEY=os.getenv("AWS_SECRET_KEY")

#Model Configurations
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
MODEL_NAME = os.getenv("MODEL_NAME", "gpt-4o")
MAX_TOKENS = int(os.getenv("MAX_TOKENS", "2048"))
TEMPERATURE = float(os.getenv("TEMPERATURE", "0.7"))

#Embedding Model
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL_NAME", "titan-embed-text-v2")
AWS_EMBEDDING_MODEL = os.getenv("AWS_EMBEDDING_MODEL", "amazon.titan-embed-text-v2:0")

# LLM MODELS
LLAMA_MODEL = os.getenv("LLAMA_MODEL", "us.meta.llama3-2-90b-instruct-v1:0")
CHATGPT_MODEL = os.getenv("CHATGPT_MODEL", "gpt-4o")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5")


COLLECTOR_PROJECT_NAME = "async-mw-doc-new"
COLLECTOR_ENDPOINT="http://localhost:6006/v1/traces"