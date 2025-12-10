import json
import requests
from doc_ai.features.llm.aws_api import s3client

# --- Configuration ---
API_URL = "http://127.0.0.1:8000/query"
S3_BUCKET = "maintwizai"
PRE_PREFIX = "apollo/"
S3_PREFIX = f"{PRE_PREFIX}processed_pdfs/"
DATABASE_NAME = "apollo"

# --- Initialize S3 client and get doc list ---
s3_client = s3client()
response = s3_client.list_objects_v2(Bucket=S3_BUCKET, Prefix=S3_PREFIX)

available_docs = [
    obj["Key"].split("/")[-1]
    for obj in response.get("Contents", [])
    if obj["Key"].endswith((".pdf", ".txt"))
]


# --- List of test queries ---
import pandas as pd
df = pd.read_csv("Testing Questions.csv")
queries = df["Question"]

# --- Run Q&A loop ---
for idx, question in enumerate(queries, 1):
    payload = {
        "user_input": question,
        "doc_names": [],
        "chat_history": [],  # No history
        "database_name": DATABASE_NAME
    }

    print(f"\n🟡 Query {idx}: {question}")
    print("🔵 Answer:")

    response = requests.post(API_URL, json=payload, stream=True)
    full_response = ""

    for word in response.iter_lines():
        full_response += word.decode("utf-8") + " "

    print(full_response.strip())
