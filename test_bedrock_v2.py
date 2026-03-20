import boto3
import os
import json
import asyncio
from dotenv import load_dotenv

# Import the service to trigger Phoenix/OTEL setup
print("Importing service...")
try:
    from src.services.chat.service import llm as app_llm
    print("Service imported successfully.")
except Exception as e:
    print(f"Failed to import service: {e}")
    # Continue anyway

region = os.getenv("AWS_REGION")
access_key = os.getenv("AWS_ACCESS_KEY")
secret_key = os.getenv("AWS_SECRET_KEY")

print(f"Testing with Region: {region}")
print(f"Access Key: {access_key[:5]}...{access_key[-5:] if access_key else ''}")

# Try using the app's global LLM instance first
print("\nTesting with app's LLM instance...")
try:
    payload = {"inputText": "Hello from app instance"}
    # Use the sync method to avoid event loop issues in simple test
    # but we need to call bedrock_embedding which calls bedrock_client
    emb = app_llm.bedrock_embedding("Hello")
    print("Success! App LLM instance invoked Bedrock.")
except Exception as e:
    print(f"Failed with app LLM instance! Error: {e}")

# Try creating a new client AFTER service import
print("\nTesting with new client created after service import...")
client = boto3.client(
    "bedrock-runtime",
    aws_access_key_id=access_key,
    aws_secret_access_key=secret_key,
    region_name=region
)

try:
    response = client.invoke_model(
        modelId="amazon.titan-embed-text-v2:0",
        contentType="application/json",
        accept="application/json",
        body=json.dumps({"inputText": "Hello from new client"})
    )
    print("Success! New client invoked Bedrock.")
except Exception as e:
    print(f"Failed with new client! Error: {e}")
