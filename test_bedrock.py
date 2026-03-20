import boto3
import os
import json
from dotenv import load_dotenv

# Load from .env if present (though we'll rely on env vars in container)
load_dotenv()

region = os.getenv("AWS_REGION")
access_key = os.getenv("AWS_ACCESS_KEY")
secret_key = os.getenv("AWS_SECRET_KEY")

print(f"Testing with Region: {region}")
print(f"Access Key: {access_key[:5]}...{access_key[-5:] if access_key else ''}")
# Don't print secret key

client = boto3.client(
    "bedrock-runtime",
    aws_access_key_id=access_key,
    aws_secret_access_key=secret_key,
    region_name=region
)

payload = {"inputText": "Hello"}
try:
    response = client.invoke_model(
        modelId="amazon.titan-embed-text-v2:0",
        contentType="application/json",
        accept="application/json",
        body=json.dumps(payload)
    )
    print("Success! Model invoked.")
except Exception as e:
    print(f"Failed! Error: {e}")
