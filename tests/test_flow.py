import pytest
from unittest.mock import AsyncMock, MagicMock, patch
import sys
import pathlib
import asyncio

# Add project root to path
sys.path.append(str(pathlib.Path(__file__).parent.parent))

# ==========================================
# MOCKING PRE-IMPORT TO PREVENT HANGS
# ==========================================
# Mock phoenix.otel to prevent connection attempts during import
mock_phoenix = MagicMock()
sys.modules["phoenix.otel"] = mock_phoenix
sys.modules["phoenix"] = MagicMock()

# Mock opentelemetry exporter 
sys.modules["opentelemetry.exporter.otlp.proto.http.trace_exporter"] = MagicMock()
sys.modules["openinference.instrumentation.openai"] = MagicMock()

from src.features.chat.service import process_query

def test_process_query_flow_domain():
    """
    Test the process_query flow for a 'domain' intent query.
    Mocking LLM and Retriever to avoid external calls.
    """
    async def run_test():
        # Mock data
        user_query = "What is the capital of France?"
        doc_names = ["geography_doc.pdf"]
        db_name = "test_db"
        tag = "test_tag"
        
        # Mocks
        with patch("src.features.chat.service.llm") as mock_llm, \
             patch("src.features.chat.service.search_and_unpack_results", new_callable=AsyncMock) as mock_search, \
             patch("src.features.chat.service.get_prompt_template") as mock_get_template:
            
            mock_llm.openai_invoke.return_value = '{"type": "domain", "content": "Looking up information..."}'
            
            mock_search.return_value = {
                "vector_search": {
                    "text": ["Paris is the capital of France."],
                    "image_path": []
                }
            }
            
            mock_template_instance = MagicMock()
            mock_template_instance.format.return_value = "Formatted Prompt"
            mock_get_template.return_value = mock_template_instance
            
            # Since service.py uses: for chunk in llm.openai_stream(...) (sync iterator)
            mock_llm.openai_stream.return_value = ["Paris ", "is ", "the ", "capital."]
            
            # Execution
            chunks = []
            async for chunk in process_query(user_query, doc_names, [], db_name, tag):
                chunks.append(chunk)
                
            # Verification
            assert "".join(chunks) == "Paris is the capital."
            
            mock_llm.openai_invoke.assert_called_once()
            mock_search.assert_called_once()
            mock_llm.openai_stream.assert_called_once()

    asyncio.run(run_test())

def test_process_query_flow_generic():
    """
    Test the process_query flow for a 'generic' intent query (no retrieval).
    """
    async def run_test():
        user_query = "Hello"
        
        with patch("src.features.chat.service.llm") as mock_llm, \
             patch("src.features.chat.service.search_and_unpack_results", new_callable=AsyncMock) as mock_search:
                 
            mock_llm.openai_invoke.return_value = '{"type": "generic", "content": "Hello there!"}'
            
            chunks = []
            async for chunk in process_query(user_query, [], [], "db", "tag"):
                chunks.append(chunk)
                
            assert "".join(chunks) == "Hello there!"
            
            mock_search.assert_not_called()
            mock_llm.openai_stream.assert_not_called()

    asyncio.run(run_test())
