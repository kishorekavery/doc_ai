import asyncio
import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from src.utils.memory.memory_manager import AsyncPostgresChatMessageHistory, AsyncPGVectorStore, MemoryManager
from langchain_core.messages import HumanMessage, AIMessage

@pytest.mark.asyncio
async def test_async_postgres_chat_history():
    """Test AsyncPostgresChatMessageHistory methods."""
    with patch("src.utils.memory.memory_manager.get_postgres_connection") as mock_conn_func:
        mock_conn = AsyncMock()
        mock_conn_func.return_value = mock_conn
        
        # Mock fetch for get_messages
        mock_conn.fetch.return_value = [
            {"message_type": "human", "content": "Hello"},
            {"message_type": "ai", "content": "Hi there"}
        ]
        
        history = AsyncPostgresChatMessageHistory("session_123", "db_name")
        
        # Test add_message
        await history.add_message(HumanMessage(content="New message"))
        mock_conn.execute.assert_called()
        
        # Test get_messages
        messages = await history.get_messages()
        assert len(messages) == 2
        assert isinstance(messages[0], HumanMessage)
        assert messages[0].content == "Hello"
        assert isinstance(messages[1], AIMessage)
        assert messages[1].content == "Hi there"

@pytest.mark.asyncio
async def test_async_pg_vector_store():
    """Test AsyncPGVectorStore methods."""
    with patch("src.utils.memory.memory_manager.get_postgres_connection") as mock_conn_func:
        mock_conn = AsyncMock()
        mock_conn_func.return_value = mock_conn
        
        mock_emb_service = MagicMock()
        mock_emb_service.abedrock_embedding = AsyncMock(return_value=[0.1] * 1024)
        
        store = AsyncPGVectorStore("db_name", mock_emb_service)
        
        # Test add_texts
        mock_conn.fetchrow.return_value = {"id": 1}
        ids = await store.aadd_texts(["some text"], metadatas=[{"session_id": "session_123"}])
        assert ids == ["1"]
        mock_emb_service.abedrock_embedding.assert_called_with("some text")
        
        # Test similarity_search
        mock_conn.fetch.return_value = [
            {"content": "result text", "session_id": "session_123"}
        ]
        docs = await store.asimilarity_search("query", filter={"session_id": "session_123"})
        assert len(docs) == 1
        assert docs[0].page_content == "result text"
        assert docs[0].metadata["session_id"] == "session_123"

@pytest.mark.asyncio
async def test_memory_manager_interface():
    """Test MemoryManager returns correct objects."""
    manager = MemoryManager("db_name")
    
    history = manager.get_chat_history("session_1")
    assert isinstance(history, AsyncPostgresChatMessageHistory)
    assert history.session_id == "session_1"
    
    store = manager.get_vector_store()
    assert isinstance(store, AsyncPGVectorStore)
