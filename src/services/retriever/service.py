import asyncio

from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode, SpanKind
from openinference.semconv.trace import SpanAttributes, OpenInferenceSpanKindValues

from src.config import get_logger, TOP_K, RERANK_ENABLED, RERANK_MODEL, TABLE_NAME, SCHEMA
from src.db import get_postgres_connection
from src.services.llm import LLMService
from src.utils import load_yaml
from .reranker import BGERerankerAdapter

logger = get_logger(__name__)


def safe_set_status(span, status):
    try:
        span.set_status(status)
    except Exception:
        pass


class NoOpSpan:
    def set_attribute(self, *args, **kwargs):
        pass

    def set_status(self, *args, **kwargs):
        pass


class RetrieverService:
    """Vector search over pgvector with optional BGE cross-encoder reranking."""

    def __init__(self, llm=None, reranker=None, rerank_enabled=None):
        self.llm = llm or LLMService()
        self.queries = load_yaml("src/config/db_queries.yml")
        self.rerank_enabled = RERANK_ENABLED if rerank_enabled is None else rerank_enabled
        if reranker is not None:
            self.reranker = reranker
        else:
            self.reranker = BGERerankerAdapter(model_name=RERANK_MODEL) if self.rerank_enabled else None

    def _retrieval_query(self, file_type: str) -> str:
        template = self.queries["db"]["retrieve"][file_type]["query"]
        return template.format(schema=SCHEMA, table_name=TABLE_NAME)

    async def search_vector_store(
        self,
        query_embedding,
        top_k=TOP_K,
        doc_names=None,
        db_name=None,
        content_type=None,
        query_type="pdf",
        span=None,
        ctx=None,
    ):
        conn = await get_postgres_connection(db_name)
        if not conn:
            logger.debug("No connection to PostgreSQL. Exiting.")
            if span:
                span.set_status(Status(StatusCode.ERROR, description="No PostgreSQL connection"))
                span.set_attribute("error.message", "No connection to PostgreSQL")
            return []

        try:
            base_query = self._retrieval_query(query_type)

            conditions = []
            params = [str(query_embedding)]

            if doc_names and query_type != "pdf_sections":
                # pdf_sections has no doc_name column, so name filtering is skipped there
                placeholders = ",".join(f"${i+2}" for i in range(len(doc_names)))
                conditions.append(f"doc_name IN ({placeholders})")
                params.extend(list(doc_names))

            if content_type and query_type != "pdf_sections":
                param_idx = len(params) + 1
                conditions.append(f"content_type = ${param_idx}")
                params.append(content_type)

            params.append(top_k)
            limit_idx = len(params)

            query = base_query
            if conditions:
                query += " AND " + " AND ".join(conditions)

            query += f" ORDER BY similarity DESC LIMIT ${limit_idx}"

            logger.debug(f"Executing query on {db_name}: {query}")

            results = await conn.fetch(query, *params)
            logger.debug(f"Found {len(results)} results")
            return results

        except Exception as e:
            if span:
                span.set_status(Status(StatusCode.ERROR, description=f"Error in async vector search: {str(e)}"))
                span.set_attribute("error.message", str(e))
            logger.error(f"Error in async vector search: {e}", exc_info=True)
            return []
        finally:
            await conn.close()

    async def search_and_unpack_results(self, query, doc_name, db_name, content_type=None, span=None, ctx=None):
        span = span or NoOpSpan()
        try:
            query_embedding = self.llm.bedrock_embedding(query)
            span.set_attribute("retriever.query_embedding", query_embedding[:100])
            start_time = asyncio.get_event_loop().time()

            # Direct vector search on chunks; over-retrieve when reranking will narrow the set
            retrieval_k = TOP_K * 3 if self.rerank_enabled else TOP_K
            
            final_results = await self.search_vector_store(
                query_embedding,
                top_k=retrieval_k,
                doc_names=doc_name,
                db_name=db_name,
                content_type=content_type,
                span=span,
                ctx=ctx,
            )

            end_time = asyncio.get_event_loop().time()
            span.set_attribute("retriever.time_taken", end_time - start_time)
            logger.debug(f"Time taken for direct vector search: {end_time - start_time} seconds")

            similarities = []
            if self.rerank_enabled and self.reranker and final_results:
                tracer = trace.get_tracer(__name__)
                with tracer.start_as_current_span(
                    "reranker",
                    kind=SpanKind.INTERNAL,
                    attributes={
                        SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.RERANKER.value,
                        SpanAttributes.INPUT_VALUE: query,
                    }
                ) as rerank_span:
                    logger.debug(f"Reranking {len(final_results)} chunks with BGE Reranker ({RERANK_MODEL})...")
                    docs_to_rerank = [res[2] or "" for res in final_results]
                    ranked_indices = self.reranker.rerank(query, docs_to_rerank, top_k=TOP_K)

                    reranked_results = []
                    for idx, score in ranked_indices:
                        reranked_results.append(final_results[idx])
                        similarities.append(score)
                    final_results = reranked_results
                    logger.debug(f"Reranking complete. Selected top {len(final_results)} chunks.")
                    
                    # Store output metadata
                    rerank_span.set_attribute(SpanAttributes.OUTPUT_VALUE, str([{"doc": r[1], "score": s} for r, s in zip(final_results, similarities)]))

            unpacked_results = {
                "vector_search": {
                    "doc_id": [],
                    "doc_name": [],
                    "text": [],
                    "image_path": [],
                    "page_number": [],
                    "similarity": [],
                    "chunk_number": [],
                    "content_type": [],
                    "section_id": [],
                    "topic_keywords": [],
                    "json_table": [],
                }
            }

            vs = unpacked_results["vector_search"]
            for idx, result in enumerate(final_results or []):
                # Row columns: doc_id [0], doc_name [1], text [2], image_path [3], page_number [4],
                # chunk_number [5], content_type [6], section_id [7], topic_keywords [8],
                # json_table [9], similarity [10] (only present on the plain chunks query)
                vs["doc_id"].append(result[0])
                vs["doc_name"].append(result[1])
                vs["text"].append(result[2])
                vs["image_path"].append(result[3])
                vs["page_number"].append(result[4])
                vs["chunk_number"].append(result[5])
                vs["content_type"].append(result[6])
                vs["section_id"].append(result[7])
                vs["topic_keywords"].append(result[8])
                vs["json_table"].append(result[9])

                if self.rerank_enabled and self.reranker:
                    sim = similarities[idx]
                else:
                    try:
                        sim = result[10]
                    except IndexError:
                        sim = 1.0
                vs["similarity"].append(sim)

            md_parts = ["### Retrieved Chunks\n"]
            for idx, result in enumerate(final_results or []):
                doc_name = result[1]
                page_num = result[4]
                chunk_num = result[5]
                content_type = result[6]
                text_content = result[2]
                
                if self.rerank_enabled and self.reranker:
                    sim = similarities[idx]
                else:
                    try:
                        sim = result[10]
                    except IndexError:
                        sim = 1.0
                
                md_parts.append(
                    f"#### Chunk {idx + 1} | Document: `{doc_name}` | Page: `{page_num}` (Chunk #{chunk_num}) | Type: `{content_type}` | Similarity: `{sim:.4f}`\n"
                    f"```text\n{text_content}\n```\n"
                )
            markdown_output = "\n".join(md_parts)

            span.set_attribute("retriever.vector_results", str(unpacked_results))
            span.set_attribute("retriever.info", markdown_output)
            span.set_attribute(SpanAttributes.OUTPUT_VALUE, markdown_output)
            span.set_status(Status(StatusCode.OK))
            logger.debug(f"Retrieved {len(vs['doc_id'])} results")
            for i in range(len(vs["doc_id"])):
                logger.debug(
                    f"Doc ID: {vs['doc_id'][i]}, Doc Name: {vs['doc_name'][i]}, Text: {vs['text'][i]}, "
                    f"Image Path: {vs['image_path'][i]}, Page Number: {vs['page_number'][i]}, "
                    f"Chunk Number: {vs['chunk_number'][i]}, Content Type: {vs['content_type'][i]}, "
                    f"Section ID: {vs['section_id'][i]}, Topic Keywords: {vs['topic_keywords'][i]}, "
                    f"JSON Table: {vs['json_table'][i]}, Similarity: {vs['similarity'][i]}"
                )
            return unpacked_results

        except Exception as e:
            safe_set_status(span, Status(StatusCode.ERROR, description="Error searching store"))
            span.set_attribute("error.message", str(e))
            logger.error(f"Error searching store: {e}")
            return None


retriever_service = RetrieverService()


async def search_vector_store(*args, **kwargs):
    return await retriever_service.search_vector_store(*args, **kwargs)


async def search_and_unpack_results(*args, **kwargs):
    return await retriever_service.search_and_unpack_results(*args, **kwargs)
