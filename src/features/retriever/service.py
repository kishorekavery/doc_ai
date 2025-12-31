from src.database.postgres import get_postgres_connection
from src.features.llm.llm_service import LLMService
from src.config.settings import TOP_K
from src.config.settings import TABLE_NAME, SCHEMA
import asyncio

from opentelemetry import trace
from opentelemetry.trace import SpanKind, Status, StatusCode
from openinference.semconv.trace import SpanAttributes, OpenInferenceSpanKindValues

llm = LLMService()

async def search_vector_store(query_embedding, top_k = TOP_K, doc_names=None, db_name=None, span = None, ctx = None):
    conn = await get_postgres_connection(db_name)
    if not conn:
        print("No connection to PostgreSQL. Exiting.")
        span.set_status(Status(StatusCode.ERROR, description="No PostgreSQL connection"))
        span.set_attribute("error.message", "No connection to PostgreSQL")
        return []

    try:
        # await conn.execute("SET search_path TO ai")

        if doc_names:
            placeholders = ','.join(f"${i+2}" for i in range(len(doc_names)))
            query = f"""
                SELECT doc_id, doc_name, text, image_path, page_number,
                       1 - (embedding <=> $1) AS similarity, chunk_number
                FROM {SCHEMA}.{TABLE_NAME}
                WHERE doc_name IN ({placeholders})
                ORDER BY similarity DESC
                LIMIT ${len(doc_names) + 2};
            """
            params = [str(query_embedding)] + doc_names + [top_k]
        else:
            query = f"""
                SELECT doc_id, doc_name, text, image_path, page_number,
                       1 - (embedding <=> $1) AS similarity, chunk_number
                FROM {SCHEMA}.{TABLE_NAME}
                ORDER BY similarity DESC
                LIMIT $2;
            """
            params = [str(query_embedding), top_k]

        results = await conn.fetch(query, *params)
        return results

    except Exception as e:
        span.set_status(Status(StatusCode.ERROR, description="Error in async vector search"))
        span.set_attribute("error.message", str(e))
        print(f"Error in async vector search: {e}")
        return []
    finally:
        await conn.close()

async def search_and_unpack_results(query, doc_name, db_name, span = None, ctx = None):
   
    try:
        query_embedding = llm.bedrock_embedding(query)
        span.set_attribute("retriever.query_embedding", query_embedding[:100])
        start_time = asyncio.get_event_loop().time()
        vector_results = await search_vector_store(query_embedding, top_k=TOP_K, doc_names=doc_name, db_name=db_name)
        end_time = asyncio.get_event_loop().time()
        span.set_attribute("retriever.time_taken", end_time - start_time)
        print(f"Time taken for vector search: {end_time - start_time} seconds")
        print("Vector Search Results:", vector_results)

        unpacked_results = {
            "vector_search": {
                "doc_id": [],
                "doc_name": [],
                "text": [],
                "image_path": [],
                "page_number": [],
                "similarity": [],
                "chunk_number": []
             } 
        }

        if vector_results:
            for result in vector_results:
                unpacked_results["vector_search"]["doc_id"].append(result[0])
                unpacked_results["vector_search"]["doc_name"].append(result[1])
                unpacked_results["vector_search"]["text"].append(result[2])
                unpacked_results["vector_search"]["image_path"].append(result[3])
                unpacked_results["vector_search"]["page_number"].append(result[4])
                unpacked_results["vector_search"]["similarity"].append(result[5])
                unpacked_results["vector_search"]["chunk_number"].append(result[6])
        span.set_attribute("retriever.vector_results", str(unpacked_results)) 
        span.set_attribute(SpanAttributes.OUTPUT_VALUE, str(unpacked_results))
        span.set_status(Status(StatusCode.OK))
        return unpacked_results

    except Exception as e:
        span.set_status(Status(StatusCode.ERROR, description="Error searching store"))
        span.set_attribute("error.message", str(e))
        print(f"Error searching store: {e}")
        return None


# import asyncio
# from src.database.postgres import get_postgres_connection
# from src.features.llm.llm_service import LLMService

# from opentelemetry import trace
# from opentelemetry.trace import SpanKind, Status, StatusCode
# from openinference.semconv.trace import SpanAttributes, OpenInferenceSpanKindValues

# llm = LLMService()
# tracer = trace.get_tracer(__name__)


# async def search_vector_store(query_embedding, top_k=8, doc_names=None, db_name=None):
#     # Span around DB vector search
#     with tracer.start_as_current_span(
#         "vector_search_db",
#         kind=SpanKind.CLIENT,
#         attributes={
#             SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.RETRIEVER.value,
#             "retriever.db_name": db_name or "default",
#             "retriever.top_k": top_k,
#         },
#     ) as span:
#         conn = await get_postgres_connection(db_name)
#         if not conn:
#             span.set_status(Status(StatusCode.ERROR, description="No PostgreSQL connection"))
#             span.set_attribute("error.message", "No connection to PostgreSQL")
#             print("No connection to PostgreSQL. Exiting.")
#             return []

#         try:
#             if doc_names:
#                 placeholders = ",".join(f"${i+2}" for i in range(len(doc_names)))
#                 query = f"""
#                     SELECT doc_id, doc_name, text, image_path, page_number,
#                            1 - (embedding <=> $1) AS similarity, chunk_number
#                     FROM ai.pdf_doc_2
#                     WHERE doc_name IN ({placeholders})
#                     ORDER BY similarity DESC
#                     LIMIT ${len(doc_names) + 2};
#                 """
#                 params = [str(query_embedding)] + doc_names + [top_k]
#             else:
#                 query = """
#                     SELECT doc_id, doc_name, text, image_path, page_number,
#                            1 - (embedding <=> $1) AS similarity, chunk_number
#                     FROM ai.pdf_doc_2
#                     ORDER BY similarity DESC
#                     LIMIT $2;
#                 """
#                 params = [str(query_embedding), top_k]

#             start = asyncio.get_event_loop().time()
#             results = await conn.fetch(query, *params)
#             duration = asyncio.get_event_loop().time() - start

#             span.set_attribute("retriever.row_count", len(results))
#             span.set_attribute("retriever.latency_seconds", duration)

#             return results

#         except Exception as e:
#             span.record_exception(e)
#             span.set_status(Status(StatusCode.ERROR, description=str(e)))
#             print(f"Error in async vector search: {e}")
#             return []
#         finally:
#             await conn.close()


# async def search_and_unpack_results(query, doc_name, db_name):
#     # High-level retriever span: embedding + DB search
#     with tracer.start_as_current_span(
#         "retrieval_pipeline",
#         kind=SpanKind.INTERNAL,
#         attributes={
#             SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.RETRIEVER.value,
#             SpanAttributes.INPUT_VALUE: query,
#         },
#     ) as span:
#         try:
#             # 1) Embedding span (Bedrock)
#             with tracer.start_as_current_span(
#                 "bedrock_embedding",
#                 kind=SpanKind.CLIENT,
#                 attributes={
#                     SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.EMBEDDING.value,
#                 },
#             ) as embed_span:
#                 start_embed = asyncio.get_event_loop().time()
#                 query_embedding = llm.bedrock_embedding(query)
#                 embed_duration = asyncio.get_event_loop().time() - start_embed
#                 embed_span.set_attribute("embedding.model", "amazon.titan-embed-text-v2:0")
#                 embed_span.set_attribute("embedding.latency_seconds", embed_duration)

#             # 2) Vector DB search
#             start_time = asyncio.get_event_loop().time()
#             vector_results = await search_vector_store(
#                 query_embedding, top_k=8, doc_names=doc_name, db_name=db_name
#             )
#             end_time = asyncio.get_event_loop().time()
#             span.set_attribute("retriever.total_latency_seconds", end_time - start_time)

#             print(f"Time taken for vector search: {end_time - start_time} seconds")
#             print("Vector Search Results:", vector_results)

#             unpacked_results = {
#                 "vector_search": {
#                     "doc_id": [],
#                     "doc_name": [],
#                     "text": [],
#                     "image_path": [],
#                     "page_number": [],
#                     "similarity": [],
#                     "chunk_number": [],
#                 }
#             }

#             if vector_results:
#                 for result in vector_results:
#                     unpacked_results["vector_search"]["doc_id"].append(result[0])
#                     unpacked_results["vector_search"]["doc_name"].append(result[1])
#                     unpacked_results["vector_search"]["text"].append(result[2])
#                     unpacked_results["vector_search"]["image_path"].append(result[3])
#                     unpacked_results["vector_search"]["page_number"].append(result[4])
#                     unpacked_results["vector_search"]["similarity"].append(result[5])
#                     unpacked_results["vector_search"]["chunk_number"].append(result[6])

#                 span.set_attribute("retriever.doc_count", len(unpacked_results["vector_search"]["doc_id"]))
#             else:
#                 span.set_attribute("retriever.doc_count", 0)

#             span.set_attribute(SpanAttributes.OUTPUT_VALUE, "retrieval_ok")
#             span.set_status(Status(StatusCode.OK))
#             return unpacked_results

#         except Exception as e:
#             span.record_exception(e)
#             span.set_status(Status(StatusCode.ERROR, description=str(e)))
#             print(f"Error searching store: {e}")
#             return None
