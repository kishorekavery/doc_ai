import asyncio
import asyncpg
import os
from dotenv import load_dotenv

async def check_extensions():
    load_dotenv()
    host = os.getenv("DB_HOST", "3.7.115.245")
    database = os.getenv("DB_NAME", "apollo")
    user = os.getenv("DB_USERNAME", "Kishore")
    password = os.getenv("DB_PASSWORD", "KwAN#pu852!*")
    port = os.getenv("DB_PORT", "5432")

    conn = await asyncpg.connect(user=user, password=password, database=database, host=host, port=port)
    
    print("\n--- INSTALLED EXTENSIONS ---")
    exts = await conn.fetch("SELECT extname FROM pg_extension")
    for e in exts:
        print(f"- {e['extname']}")

    await conn.close()

if __name__ == "__main__":
    asyncio.run(check_extensions())
