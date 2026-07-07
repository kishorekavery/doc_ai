import asyncio
import pathlib
import sys
from unittest.mock import AsyncMock, MagicMock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from src.services.retriever.service import RetrieverService

# Row columns: doc_id, doc_name, text, image_path, page_number, chunk_number,
# content_type, section_id, topic_keywords, json_table, similarity
CHUNK_ROW_1 = ("id1", "doc1", "hello world", None, 1, 0, "text", "sec1", "[]", "{}", 0.95)
CHUNK_ROW_2 = ("id2", "doc1", "another text", None, 1, 1, "text", "sec2", "[]", "{}", 0.85)


def make_service(rerank_enabled, reranker=None):
    llm = MagicMock()
    llm.bedrock_embedding.return_value = [0.1, 0.2, 0.3]
    return RetrieverService(llm=llm, reranker=reranker, rerank_enabled=rerank_enabled)


def test_search_and_unpack_results_success():
    """Validate that the service returns correctly unpacked results."""
    service = make_service(rerank_enabled=False)
    service.search_vector_store = AsyncMock(return_value=[CHUNK_ROW_1])

    result = asyncio.run(service.search_and_unpack_results("test query", "doc1", "testdb"))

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
    """Validate that the service correctly reranks results and returns top_k."""
    reranker = MagicMock()
    # Reranker says index 1 is best, index 0 is second
    reranker.rerank.return_value = [(1, 0.99), (0, 0.92)]

    service = make_service(rerank_enabled=True, reranker=reranker)
    service.search_vector_store = AsyncMock(return_value=[CHUNK_ROW_1, CHUNK_ROW_2])

    result = asyncio.run(service.search_and_unpack_results("test query", "doc1", "testdb"))

    assert result is not None
    vs = result["vector_search"]

    # doc_id 'id2' comes first because of the reranker
    assert vs["doc_id"] == ["id2", "id1"]
    assert vs["similarity"] == [0.99, 0.92]
