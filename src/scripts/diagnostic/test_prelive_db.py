import pytest
import asyncpg
import asyncio

def test_prelive_db_connection():
    host = "3.7.115.245"
    database = "apollo"
    user = "Kishore"
    password = "KwAN#pu852!*"
    port = "5432"

    async def connect_and_query():
        conn = await asyncpg.connect(
            user=user,
            password=password,
            database=database,
            host=host,
            port=port,
            timeout=10
        )
        version = await conn.fetchval('SELECT version()')
        select = await conn.fetch(" SELECT table_name FROM information_schema.tables WHERE table_schema = 'ai' AND table_type = 'BASE TABLE'")
        print("data:",select)
        await conn.close()
        return version

    try:
        version = asyncio.run(connect_and_query())
        assert version is not None, "Failed to fetch PostgreSQL version"
        print(f"\nSuccessfully connected! PostgreSQL Version: {version}")
    except Exception as e:
        pytest.fail(f"Could not connect to database with provided credentials: {e}")

if __name__ == "__main__":
    test_prelive_db_connection()
