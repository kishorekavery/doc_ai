import asyncio
import asyncpg
import os
from dotenv import load_dotenv

async def check_local_db():
    print("Connecting to localhost:5432 as admin...")
    try:
        conn = await asyncpg.connect(
            user="admin",
            password="admin123",
            database="apollo",
            host="localhost",
            port="5432",
            timeout=2
        )
        print("Connected to LOCAL DB!")
        
        print("\n--- TABLES IN SCHEMA 'ai' ---")
        tables = await conn.fetch("SELECT table_name FROM information_schema.tables WHERE table_schema = 'ai'")
        for t in tables:
            print(f"- {t['table_name']}")
            
        await conn.close()
    except Exception as e:
        print(f"Local DB connection failed: {e}")

if __name__ == "__main__":
    asyncio.run(check_local_db())
