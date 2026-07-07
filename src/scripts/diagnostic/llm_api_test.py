import json
import boto3
import requests
import sys
import os

# Add the project src/ to sys.path so `config.settings` resolves correctly
_script_dir = os.path.dirname(os.path.abspath(__file__))
_src_dir = os.path.dirname(os.path.dirname(_script_dir))
sys.path.insert(0, _src_dir)

from config.settings import OPENAI_API_KEY,AWS_SECRET_KEY,AWS_REGION,AWS_ACCESS_KEY,BEDROCK_MODEL,AWS_EMBEDDING_MODEL

# =========================
# OPENAI TEST
# =========================

def test_openai():
    print("\n========== OPENAI TEST ==========")

    url = "https://api.openai.com/v1/chat/completions"

    headers = {
        "Authorization": f"Bearer {OPENAI_API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": "gpt-4o-mini",
        "messages": [
            {
                "role": "user",
                "content": "hello"
            }
        ]
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=60
        )

        print("STATUS:", response.status_code)
        print(response.json())

    except Exception as e:
        print("FAILED:", str(e))


# =========================
# BEDROCK CLIENT
# =========================

def get_bedrock_client():
    return boto3.client(
        "bedrock-runtime",
        aws_access_key_id=AWS_ACCESS_KEY,
        aws_secret_access_key=AWS_SECRET_KEY,
        region_name=AWS_REGION
    )


# =========================
# BEDROCK LLAMA TEST
# =========================

def test_bedrock_llama():
    print("\n========== BEDROCK LLAMA TEST ==========")

    client = get_bedrock_client()

    payload = {
        "prompt": "hello",
        "max_gen_len": 50,
        "temperature": 0.5
    }

    try:
        response = client.invoke_model(
            modelId=BEDROCK_MODEL,
            body=json.dumps(payload),
            contentType="application/json",
            accept="application/json"
        )

        result = json.loads(
            response["body"].read().decode()
        )

        print("SUCCESS")
        print(result)

    except Exception as e:
        print("FAILED:", str(e))


# =========================
# TITAN EMBEDDING TEST
# =========================

def test_titan_embedding():
    print("\n========== TITAN EMBEDDING TEST ==========")

    client = get_bedrock_client()

    payload = {
        "inputText": "hello world"
    }

    try:
        response = client.invoke_model(
            modelId=AWS_EMBEDDING_MODEL,
            body=json.dumps(payload),
            contentType="application/json",
            accept="application/json"
        )

        result = json.loads(
            response["body"].read().decode()
        )

        print("SUCCESS")
        print("Embedding Length:", len(result["embedding"]))

    except Exception as e:
        print("FAILED:", str(e))


# =========================
# MAIN
# =========================

if __name__ == "__main__":

    test_openai()

    test_bedrock_llama()

    test_titan_embedding()