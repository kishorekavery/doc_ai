# test_api_integration.py

import pytest
import requests
import subprocess
import time
import sys
from typing import Generator

# ---------------------------
# Configuration
# ---------------------------

import os
import sys

API_HOST = "http://127.0.0.1"
API_PORT = 8001
API_BASE_URL = f"{API_HOST}:{API_PORT}"
HEALTH_ENDPOINT = f"{API_BASE_URL}/health"
QUERY_ENDPOINT = f"{API_BASE_URL}/query"

API_CMD = [
    sys.executable,
    "-m",
    "uvicorn",
    "src.web.api:app",
    "--port",
    str(API_PORT),
]

# session level api lifecycle

@pytest.fixture(scope="session", autouse=True)
def start_api() -> Generator[None, None, None]:
    """
    Starts the API before tests and shuts it down after.
    """

    proc = subprocess.Popen(API_CMD)
    print(f"\n🚀 Started API (pid={proc.pid})")

    # Wait until API is healthy
    start = time.time()
    timeout = 90

    while time.time() - start < timeout:
        try:
            r = requests.get(HEALTH_ENDPOINT)
            if r.status_code == 200 and r.json().get("status") == "ok":
                print("✅ API is ready")
                break
        except Exception:
            pass
        time.sleep(2)
    else:
        proc.terminate()
        pytest.exit("❌ API did not become ready in time", returncode=1)

    yield  # 🔹 Tests run here

    # Teardown
    proc.terminate()
    proc.wait()
    print("🛑 API stopped")

# ---------------------------
# URL Fixtures
# ---------------------------

@pytest.fixture
def health_url() -> str:
    return HEALTH_ENDPOINT

@pytest.fixture
def query_url() -> str:
    return QUERY_ENDPOINT

#test_integration

def test_api_is_running(health_url):
    response = requests.get(health_url)

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

def test_chat_query_returns_non_empty_response(query_url):
    payload = {
        "user_input": "What is TensorFlow?",
        "doc_names": [],
        "chat_history": [],
        "database_name": "",
        "tag": "document",
    }

    response = requests.post(query_url, json=payload)

    assert response.status_code == 200

    content = extract_response_text(response)
    print(f"\nLLM Response:\n{content}")

    assert content.strip(), "LLM returned empty response"

#helpers

def extract_response_text(resp: requests.Response) -> str:
    """
    Handles both streaming and normal responses.
    """
    try:
        lines = list(resp.iter_lines())
        if lines:
            return " ".join(
                line.decode("utf-8") for line in lines if line
            )
    except Exception:
        pass

    return resp.text or ""
