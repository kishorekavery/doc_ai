import asyncio
import asyncpg
import os
from dotenv import load_dotenv

async def find_vector_tables():
    load_dotenv()
    host = os.getenv("DB_HOST", "3.7.115.245")
    database = os.getenv("DB_NAME", "apollo")
    user = os.getenv("DB_USERNAME", "Kishore")
    password = os.getenv("DB_PASSWORD", "KwAN#pu852!*")
    port = os.getenv("DB_PORT", "5432")

    conn = await asyncpg.connect(user=user, password=password, database=database, host=host, port=port)
    
    print("\n--- TABLES WITH 'embedding' COLUMN ---")
    columns = await conn.fetch("""
        SELECT table_schema, table_name, column_name, data_type
        FROM information_schema.columns 
        WHERE column_name = 'embedding'
    """)
    for c in columns:
        print(f"{c['table_schema']}.{c['table_name']} ({c['data_type']})")

    await conn.close()

if __name__ == "__main__":
    asyncio.run(find_vector_tables())
