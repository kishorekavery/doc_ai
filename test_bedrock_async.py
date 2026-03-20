import boto3
import os
import json
import asyncio
from concurrent.futures import ThreadPoolExecutor
from dotenv import load_dotenv

# Import the service to trigger Phoenix/OTEL setup
print("Importing service...")
try:
    from src.services.chat.service import llm as app_llm
    print("Service imported successfully.")
except Exception as e:
    print(f"Failed to import service: {e}")

async def test_async_bedrock():
    region = os.getenv("AWS_REGION")
    access_key = os.getenv("AWS_ACCESS_KEY")
    secret_key = os.getenv("AWS_SECRET_KEY")

    print(f"Testing Async with Region: {region}")
    print(f"Access Key: {access_key[:5]}...{access_key[-5:] if access_key else ''}")

    loop = asyncio.get_event_loop()
    executor = ThreadPoolExecutor(max_workers=1)

    def call_bedrock():
        print("Creating client in thread...")
        client = boto3.client(
            "bedrock-runtime",
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region
        )
        payload = {"inputText": "Hello from thread"}
        print("Invoking model in thread...")
        response = client.invoke_model(
            modelId="amazon.titan-embed-text-v2:0",
            contentType="application/json",
            accept="application/json",
            body=json.dumps(payload)
        )
        return "Success"

    try:
        result = await loop.run_in_executor(executor, call_bedrock)
        print(f"Async Result: {result}")
    except Exception as e:
        print(f"Async Failed! Error: {e}")

if __name__ == "__main__":
    asyncio.run(test_async_bedrock())
