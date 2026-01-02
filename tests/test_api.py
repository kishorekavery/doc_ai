import pytest
import requests
import pathlib
import sys

# Add project root to path
sys.path.append(str(pathlib.Path(__file__).parent.parent))

# Configuration
API_URL = "http://127.0.0.1:8001"
DATABASE_NAME = "apollo"

@pytest.fixture
def api_base_url():
    return API_URL

def test_health_check(api_base_url):
    """Verify the API is running and accessible."""
    try:
        response = requests.get(f"{api_base_url}/health")
        assert response.status_code == 200, f"Health check failed: {response.text}"
        assert response.json() == {"status": "ok"}
    except requests.exceptions.ConnectionError:
        pytest.fail("API is not running. Start it with 'uvicorn src.web.api:app --reload --port 8001'")

def test_chat_query(api_base_url):
    """Test the chat query endpoint with a sample question."""
    question = "what is Tensor flow"
    payload = {
        "user_input": question,
        "doc_names": [],
        "chat_history": [],
        "database_name": DATABASE_NAME,
        "tag": "document"  # Required field based on api.py definition
    }

    try:
        response = requests.post(f"{api_base_url}/query", json=payload, stream=True)
        assert response.status_code == 200, f"Query failed with status {response.status_code}: {response.text}"
        
        full_response = ""
        for line in response.iter_lines():
            if line:
                full_response += line.decode("utf-8") + " "
        
        # Verify we got some response back
        # Note: If LLM is not configured/mocked, this might be short or an error message string
        print(f"LLM Response: {full_response.strip()}")
        assert len(full_response.strip()) > 0, "Received empty response from LLM"
        
    except requests.exceptions.ConnectionError:
        pytest.fail("API connection failed. Ensure the server is running.")
