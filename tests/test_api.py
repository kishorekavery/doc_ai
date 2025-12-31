import json
import requests
import pathlib
import asyncio
import sys
sys.path.append(str(pathlib.Path(__file__).parent.parent))
# from src.database.postgres import get_postgres_connection
# from src.config.settings import TABLE_NAME, SCHEMA

# --- Configuration ---
API_URL = "http://127.0.0.1:8001/query"
DATABASE_NAME = "apollo"

# async def fetch_docs():
#     db = await get_postgres_connection(DATABASE_NAME)
#     if not db:
#         print("Could not connect to database")
#         sys.exit(1)
        
#     query = f"SELECT DISTINCT(doc_name) FROM {SCHEMA}.{TABLE_NAME};"
#     try:
#         rows = await db.fetch(query, DATABASE_NAME)
#         return [row['doc_name'] for row in rows]
#     finally:
#         await db.close()

# available_docs = asyncio.run(fetch_docs())

# --- Run Q&A loop ---
def test(question):
    payload = {
        "user_input": question,
        "doc_names": [],
        "chat_history": [],  # No history
        "database_name": DATABASE_NAME
    }

    print(f"\n🟡 Query : {question}")
    print("🔵 Answer:")

    response = requests.post(API_URL, json=payload, stream=True)
    full_response = ""

    for word in response.iter_lines():
        full_response += word.decode("utf-8") + " "

    print(full_response.strip())
    return full_response.strip()

if __name__ == "__main__":
    test("what is Tensor flow")
