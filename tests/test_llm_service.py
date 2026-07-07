# tests/test_llm_service.py
"""Unit tests for LLMService.
These tests mock external dependencies such as OpenAI, Bedrock and image handling.
"""
from unittest import mock
import pytest
import sys
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from src.services import LLMService

@pytest.fixture(autouse=True)
def mock_openai_and_bedrock(monkeypatch):
    # Mock ChatOpenAI class used in openai_stream/openai_invoke
    mock_chat = mock.MagicMock()
    # stream returns iterable of objects with .content attribute
    mock_chunk = mock.MagicMock(content="Hello")
    mock_chat.return_value.stream.return_value = [mock_chunk]
    # invoke returns an object with .content and .response_metadata
    mock_response = mock.MagicMock(content="Result", response_metadata={"token_usage": {"total_tokens": 10}})
    mock_chat.return_value.invoke.return_value = mock_response
    monkeypatch.setattr("src.services.llm.llm_service.ChatOpenAI", mock_chat)

    # Mock boto3 Session and client for Bedrock
    mock_session = mock.MagicMock()
    mock_boto_client = mock.MagicMock()
    mock_session.client.return_value = mock_boto_client
    
    # bedrock embedding returns a fake body with embedding list
    mock_body = mock.MagicMock(read=mock.MagicMock(return_value=b"{\"embedding\": [0.1, 0.2]}"))
    mock_boto_client.invoke_model.return_value = {"body": mock_body}
    
    monkeypatch.setattr("src.services.llm.llm_service.boto3.Session", lambda *a, **kw: mock_session)



def test_openai_stream():
    service = LLMService()
    chunks = list(service.openai_stream(prompt="test"))
    assert chunks == ["Hello"]

def test_openai_invoke():
    service = LLMService()
    result = service.openai_invoke(prompt="test")
    assert result == "Result"

def test_bedrock_embedding():
    service = LLMService()
    embedding = service.bedrock_embedding("sample text")
    assert isinstance(embedding, list)
    assert embedding == [0.1, 0.2]
