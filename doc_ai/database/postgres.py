import asyncpg
import os
from doc_ai.config.log import get_logger
from doc_ai.config.settings import DB_USERNAME, DB_PASSWORD, DB_HOST, DB_PORT


logger = get_logger(__name__)

async def get_postgres_connection(db_name):
    """
    Asynchronously establish and return a connection to the PostgreSQL database.

    Returns:
        asyncpg connection object.
    """

    db_params = {
        'database': db_name,
        'user': DB_USERNAME,
        'password': DB_PASSWORD,
        'host': DB_HOST,
        'port': DB_PORT
    }

    try:
        conn = await asyncpg.connect(**db_params)
        logger.info("Connected to PostgreSQL database successfully.")
        return conn
    except Exception as e:
        logger.warning(f"Error connecting to PostgreSQL: {e}")
        return None

