from doc_ai.database.postgres import get_postgres_connection
from doc_ai.features.llm.aws_api import invoke_embedding_model, get_bedrock_client
import asyncio

client = get_bedrock_client()   

async def search_vector_store(query_embedding, top_k = 8, doc_names=None, db_name=None):
    conn = await get_postgres_connection(db_name)
    if not conn:
        print("No connection to PostgreSQL. Exiting.")
        return []

    try:
        # await conn.execute("SET search_path TO ai")

        if doc_names:
            placeholders = ','.join(f"${i+2}" for i in range(len(doc_names)))
            query = f"""
                SELECT doc_id, doc_name, text, image_path, page_number,
                       1 - (embedding <=> $1) AS similarity, chunk_number
                FROM ai.pdf_doc_2
                WHERE doc_name IN ({placeholders})
                ORDER BY similarity DESC
                LIMIT ${len(doc_names) + 2};
            """
            params = [str(query_embedding)] + doc_names + [top_k]
        else:
            query = """
                SELECT doc_id, doc_name, text, image_path, page_number,
                       1 - (embedding <=> $1) AS similarity, chunk_number
                FROM ai.pdf_doc_2
                ORDER BY similarity DESC
                LIMIT $2;
            """
            params = [str(query_embedding), top_k]

        results = await conn.fetch(query, *params)
        return results

    except Exception as e:
        print(f"Error in async vector search: {e}")
        return []
    finally:
        await conn.close()

async def search_and_unpack_results(query, doc_name, db_name):
   
    try:
        query_embedding = invoke_embedding_model(client, query)
        start_time = asyncio.get_event_loop().time()
        vector_results = await search_vector_store(query_embedding, top_k=8, doc_names=doc_name, db_name=db_name)
        end_time = asyncio.get_event_loop().time()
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
        return unpacked_results

    except Exception as e:
        print(f"Error searching store: {e}")
        return None