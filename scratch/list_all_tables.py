import asyncio
import asyncpg
import os
from dotenv import load_dotenv

async def list_all():
    load_dotenv()
    host = os.getenv("DB_HOST", "3.7.115.245")
    database = os.getenv("DB_NAME", "apollo")
    user = os.getenv("DB_USERNAME", "Kishore")
    password = os.getenv("DB_PASSWORD", "KwAN#pu852!*")
    port = os.getenv("DB_PORT", "5432")

    conn = await asyncpg.connect(user=user, password=password, database=database, host=host, port=port)
    
    for schema in ['ai', 'public']:
        print(f"\n--- TABLES IN SCHEMA '{schema}' ---")
        tables = await conn.fetch(f"""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = '{schema}'
        """)
        for t in tables:
            print(f"- {t['table_name']}")

    await conn.close()

if __name__ == "__main__":
    asyncio.run(list_all())
