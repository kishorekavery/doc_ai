from src.db.postgres import get_postgres_connection
from src.services.llm.llm_service import LLMService
from src.config.settings import TOP_K
from src.config.settings import TABLE_NAME, SCHEMA
import asyncio
import tabulate 

from opentelemetry import trace
from opentelemetry.trace import SpanKind, Status, StatusCode
from openinference.semconv.trace import SpanAttributes, OpenInferenceSpanKindValues

from src.utils.yaml_loader import load_yaml
QUERIES = load_yaml("src/config/db_queries.yml")

def get_insert_query(file_type: str) -> str:
    template = QUERIES["db"]["retrieve"][file_type]["query"]
    return template.format(
        schema=SCHEMA,
        table_name=TABLE_NAME
    )

llm = LLMService()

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


async def search_vector_store(query_embedding, top_k = TOP_K, doc_names=None, db_name=None, span = None, ctx = None):
    conn = await get_postgres_connection(db_name)
    if not conn:
        print("No connection to PostgreSQL. Exiting.")
        span.set_status(Status(StatusCode.ERROR, description="No PostgreSQL connection"))
        span.set_attribute("error.message", "No connection to PostgreSQL")
        return []

    try:
        base_query = get_insert_query("pdf")
        if doc_names:
            placeholders = ",".join(f"${i+2}" for i in range(len(doc_names)))
            query = f"{base_query} WHERE doc_name IN ({placeholders}) ORDER BY similarity DESC LIMIT ${len(doc_names) + 2}"
            params = [str(query_embedding)] + list(doc_names) + [top_k]
        else:
            query = f"{base_query} ORDER BY similarity DESC LIMIT $2"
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
    print("DEBUG: span at entry =", span, "type:", type(span))
    span = span or NoOpSpan()
    print("DEBUG: span after normalize =", span, "type:", type(span))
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
        print(tabulate.tabulate(unpacked_results["vector_search"], headers="keys", tablefmt="psql"))
        return unpacked_results

    except Exception as e:
        safe_set_status(span, Status(StatusCode.ERROR, description="Error searching store"))
        span.set_attribute("error.message", str(e))
        print(f"Error searching store: {e}")
        return None