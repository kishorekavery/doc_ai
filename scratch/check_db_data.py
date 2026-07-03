import asyncio
import asyncpg
import os
from dotenv import load_dotenv

async def check_db():
    load_dotenv()
    
    # DB credentials from .env
    host = os.getenv("DB_HOST", "3.7.115.245")
    database = os.getenv("DB_NAME", "apollo")
    user = os.getenv("DB_USERNAME", "Kishore")
    password = os.getenv("DB_PASSWORD", "KwAN#pu852!*")
    port = os.getenv("DB_PORT", "5432")

    print(f"Connecting to {database} on {host}:{port} as {user}...")
    
    try:
        conn = await asyncpg.connect(
            user=user,
            password=password,
            database=database,
            host=host,
            port=port,
            timeout=10
        )
        
        print("\n--- TABLES IN SCHEMA 'ai' ---")
        tables = await conn.fetch("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'ai'
        """)
        for t in tables:
            print(f"- {t['table_name']}")

        print("\n--- SAMPLE DATA FROM 'ai.knowledge_base_document' (3 rows) ---")
        try:
            rows = await conn.fetch("SELECT doc_id, doc_name, page_number, content_type FROM ai.knowledge_base_document LIMIT 3")
            for r in rows:
                print(dict(r))
        except Exception as e:
            print(f"Error fetching from knowledge_base_document: {e}")

        print("\n--- SAMPLE DATA FROM 'ai.pdf_sections' (3 rows) ---")
        try:
            rows = await conn.fetch("SELECT id, section_id, doc_id FROM ai.pdf_sections LIMIT 3")
            for r in rows:
                print(dict(r))
        except Exception as e:
            print(f"Error fetching from pdf_sections: {e}")

        await conn.close()
    except Exception as e:
        print(f"Connection failed: {e}")

if __name__ == "__main__":
    asyncio.run(check_db())
