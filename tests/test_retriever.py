import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
import sys
import pathlib
sys.path.append(str(pathlib.Path(__file__).parent.parent))
from src.services import search_and_unpack_results


def test_search_and_unpack_results_success():
    """Validate that the function returns correctly unpacked results."""

    with patch("src.services.retriever.service.llm") as mock_llm, \
         patch("src.services.retriever.service.search_vector_store", new_callable=AsyncMock) as mock_svc, \
         patch("src.services.retriever.service.RERANK_ENABLED", False):

        # ----------------------------
        # Mock embedding generation
        # ----------------------------
        mock_llm.bedrock_embedding.return_value = [0.1, 0.2, 0.3]

        # ----------------------------
        # Mock vector DB result
        mock_svc.side_effect = [
            [("id1", "doc1", "hello world", None, 1, 0, "text", "sec1", "[]", "{}", 0.95)] # Direct chunk vector search
        ]
        
        # We need to ensure the unpacked_results mapping matches the fallback chunk query indices
        # result[0]: doc_id, result[1]: doc_name, result[2]: text, result[3]: image_path, result[4]: page_number, 
        # result[5]: chunk_number, result[6]: content_type, result[7]: section_id, result[8]: topic_keywords, 
        # result[9]: json_table, result[10]: similarity


        # ----------------------------
        # Execute
        # ----------------------------
        result = asyncio.run(
            search_and_unpack_results("test query", "doc1", "testdb")
        )

        # ----------------------------
        # Assertions
        # ----------------------------
        assert result is not None
        assert "vector_search" in result

        vs = result["vector_search"]

        assert vs["doc_id"] == ["id1"]
        assert vs["doc_name"] == ["doc1"]
        assert vs["text"] == ["hello world"]
        assert vs["image_path"] == [None]
        assert vs["page_number"] == [1]
        assert vs["similarity"] == [0.95]
        assert vs["chunk_number"] == [0]


def test_search_and_unpack_results_with_rerank():
    """Validate that the function correctly reranks results and returns top_k."""
    with patch("src.services.retriever.service.llm") as mock_llm, \
         patch("src.services.retriever.service.search_vector_store", new_callable=AsyncMock) as mock_svc, \
         patch("src.services.retriever.service.RERANK_ENABLED", True), \
         patch("src.services.retriever.service.reranker") as mock_reranker:

        mock_llm.bedrock_embedding.return_value = [0.1, 0.2, 0.3]
        
        # We return two records
        mock_svc.side_effect = [
            [
                ("id1", "doc1", "hello world", None, 1, 0, "text", "sec1", "[]", "{}", 0.95),
                ("id2", "doc1", "another text", None, 1, 1, "text", "sec2", "[]", "{}", 0.85)
            ]
        ]
        
        # Reranker says index 1 is best, index 0 is second
        mock_reranker.rerank.return_value = [(1, 0.99), (0, 0.92)]
        
        result = asyncio.run(
            search_and_unpack_results("test query", "doc1", "testdb")
        )
        
        assert result is not None
        vs = result["vector_search"]
        
        # It should return doc_id 'id2' first because of the reranker
        assert vs["doc_id"] == ["id2", "id1"]
        assert vs["similarity"] == [0.99, 0.92]
