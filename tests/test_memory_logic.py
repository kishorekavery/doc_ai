import asyncio
import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from src.utils.memory.memory_manager import MemoryManager

@pytest.mark.asyncio
async def test_memory_manager_search_flow():
    """Test the MemoryManager search and add logic with mocked LLM and DB."""
    with patch("src.utils.memory.memory_manager.get_postgres_connection") as mock_conn_func, \
         patch("src.services.llm.llm_service.LLMService.abedrock_embedding") as mock_emb:
        
        # Mock LLM embedding
        mock_emb.return_value = [0.1] * 1024
        
        # Mock DB connection and results
        mock_conn = AsyncMock()
        mock_conn_func.return_value = mock_conn
        
        mock_conn.fetch.return_value = [{"content": "Previous memory content"}]
        
        manager = MemoryManager(db_name="test_db")
        
        # Test search
        results = await manager.search_memories("session_123", "some query")
        
        assert len(results) == 1
        assert results[0] == "Previous memory content"
        mock_emb.assert_called_once_with("some query")
        
        # Test add
        await manager.add_memory("session_123", "new memory")
        assert mock_emb.call_count == 2
        mock_conn.execute.assert_called()

if __name__ == "__main__":
    asyncio.run(test_memory_manager_search_flow())
