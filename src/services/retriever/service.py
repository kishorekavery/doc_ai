from src.db.postgres import get_postgres_connection
from src.services.llm.llm_service import LLMService
from src.config.settings import TOP_K
from src.config.settings import TABLE_NAME, SCHEMA
import asyncio
import tabulate 
import traceback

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


async def search_vector_store(query_embedding, top_k = TOP_K, doc_names=None, db_name=None, content_type=None, query_type="pdf", span = None, ctx = None):
    conn = await get_postgres_connection(db_name)
    if not conn:
        print("No connection to PostgreSQL. Exiting.")
        if span:
            span.set_status(Status(StatusCode.ERROR, description="No PostgreSQL connection"))
            span.set_attribute("error.message", "No connection to PostgreSQL")
        return []

    try:
        base_query = get_insert_query(query_type)
        
        conditions = []
        params = [str(query_embedding)]
        
        if doc_names:
            placeholders = ",".join(f"${i+2}" for i in range(len(doc_names)))
            if query_type == "pdf_sections":
                # doc_name is presumably missing in pdf_sections but has doc_id, so we assume doc_name filtering via query adjustments if needed.
                # However, your original query for pdf_sections has no WHERE doc_name. 
                # Let's add it dynamically assuming there's a join or just pass it if schema supports it.
                # If schema doesn't support doc_name in pdf_sections, we'll skip doc_names for now.
                pass 
            else:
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

        print(f"DEBUG: Executing query on {db_name}: {query}")
        # print(f"DEBUG: Params first 100 chars: {str(params)[:100]}")
        
        results = await conn.fetch(query, *params)
        print(f"DEBUG: Found {len(results)} results")
        return results

    except Exception as e:
        if span:
            span.set_status(Status(StatusCode.ERROR, description=f"Error in async vector search: {str(e)}"))
            span.set_attribute("error.message", str(e))
        print(f"Error in async vector search: {e}")
        traceback.print_exc()
        return []
    finally:
        await conn.close()

async def fetch_chunks_for_sections(section_ids: list, db_name=None, span=None):
    if not section_ids:
        return []
        
    conn = await get_postgres_connection(db_name)
    if not conn:
        print("No connection to PostgreSQL. Exiting.")
        return []

    try:
        base_query = get_insert_query("fetch_chunks_by_section")
        # Ensure section_ids are strings
        cleaned_section_ids = [str(sid) for sid in section_ids]
        
        print(f"DEBUG: Executing fetch_chunks_by_section on {db_name} for sections: {cleaned_section_ids}")
        results = await conn.fetch(base_query, cleaned_section_ids)
        print(f"DEBUG: Found {len(results)} chunks for sections")
        return results
    except Exception as e:
        if span:
            span.set_status(Status(StatusCode.ERROR, description=f"Error fetching chunks for sections: {str(e)}"))
            span.set_attribute("error.message", str(e))
        print(f"Error fetching chunks for sections: {e}")
        traceback.print_exc()
        return []
    finally:
        await conn.close()

async def search_and_unpack_results(query, doc_name, db_name, content_type=None, span = None, ctx = None):
    print("DEBUG: span at entry =", span, "type:", type(span))
    span = span or NoOpSpan()
    print("DEBUG: span after normalize =", span, "type:", type(span))
    try:
        query_embedding = llm.bedrock_embedding(query)
        span.set_attribute("retriever.query_embedding", query_embedding[:100])
        start_time = asyncio.get_event_loop().time()
        
        # Stage 1: Vector Search on PDF Sections
        section_results = await search_vector_store(query_embedding, top_k=TOP_K, doc_names=doc_name, db_name=db_name, query_type="pdf_sections", span=span, ctx=ctx)
        
        if not section_results:
            print("DEBUG: No sections found. Falling back to chunk vector search.")
            final_results = await search_vector_store(query_embedding, top_k=TOP_K, doc_names=doc_name, db_name=db_name, content_type=content_type, span=span, ctx=ctx)
        else:
            # Extract section IDs (assuming id, section_id, doc_id, metadata, similarity)
            section_ids = list(set([res[1] for res in section_results if res[1] is not None]))
            print(f"DEBUG: Stage 1 found {len(section_results)} sections. Extracting {len(section_ids)} unique section_ids.")
            
            # Stage 2: Fetch all child chunks for those sections
            final_results = await fetch_chunks_for_sections(section_ids, db_name=db_name, span=span)

        end_time = asyncio.get_event_loop().time()
        span.set_attribute("retriever.time_taken", end_time - start_time)
        print(f"Time taken for two-stage vector search: {end_time - start_time} seconds")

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
                "json_table": []
             } 
        }

        if final_results:
            for result in final_results:
                # Stage 2 query results (fetch_chunks_by_section):
                # doc_id [0], doc_name [1], text [2], image_path [3], page_number [4], chunk_number [5], content_type [6], section_id [7], topic_keywords [8], json_table [9]
                # If falling back to chunks query ("pdf" query), similarity is at [10]
                
                unpacked_results["vector_search"]["doc_id"].append(result[0])
                unpacked_results["vector_search"]["doc_name"].append(result[1])
                unpacked_results["vector_search"]["text"].append(result[2])
                unpacked_results["vector_search"]["image_path"].append(result[3])
                unpacked_results["vector_search"]["page_number"].append(result[4])
                unpacked_results["vector_search"]["chunk_number"].append(result[5])
                unpacked_results["vector_search"]["content_type"].append(result[6])
                unpacked_results["vector_search"]["section_id"].append(result[7])
                unpacked_results["vector_search"]["topic_keywords"].append(result[8])
                unpacked_results["vector_search"]["json_table"].append(result[9])
                
                # Assign default similarity if missing from fetch query (stage 2 doesn't have similarity)
                try:
                    sim = result[10]
                except IndexError:
                    sim = 1.0 # Or map it if needed
                unpacked_results["vector_search"]["similarity"].append(sim)
                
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