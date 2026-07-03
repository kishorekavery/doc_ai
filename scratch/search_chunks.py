import asyncio
import asyncpg
import os
from dotenv import load_dotenv

async def search_chunks():
    load_dotenv()
    host = os.getenv("DB_HOST", "3.7.115.245")
    database = os.getenv("DB_NAME", "apollo")
    user = os.getenv("DB_USERNAME", "Kishore")
    password = os.getenv("DB_PASSWORD", "KwAN#pu852!*")
    port = os.getenv("DB_PORT", "5432")

    conn = await asyncpg.connect(user=user, password=password, database=database, host=host, port=port)
    
    print("\n--- TABLES WITH 'chunk' IN NAME ---")
    tables = await conn.fetch("""
        SELECT table_schema, table_name 
        FROM information_schema.tables 
        WHERE table_name ILIKE '%chunk%'
    """)
    for t in tables:
        print(f"{t['table_schema']}.{t['table_name']}")
        
    await conn.close()

if __name__ == "__main__":
    asyncio.run(search_chunks())
