import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
import sys
import pathlib
sys.path.append(str(pathlib.Path(__file__).parent.parent))
from src.services.retriever.service import search_and_unpack_results


def test_search_and_unpack_results_success():
    """Validate that the function returns correctly unpacked results."""

    with patch("src.services.retriever.service.llm") as mock_llm, \
         patch("src.services.retriever.service.search_vector_store", new_callable=AsyncMock) as mock_search_vector_store:

        # ----------------------------
        # Mock embedding generation
        # ----------------------------
        mock_llm.bedrock_embedding.return_value = [0.1, 0.2, 0.3]

        # ----------------------------
        # Mock vector DB result
        # Each tuple must match:
        # (doc_id, doc_name, text, image_path, page_number, similarity, chunk_number)
        # ----------------------------
        mock_search_vector_store.return_value = [
            ("id1", "doc1", "hello world", None, 1, 0.95, 0)
        ]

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
