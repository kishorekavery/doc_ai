import asyncpg
import os
from llm_inv.log import get_logger

logger = get_logger(__name__)

async def get_postgres_connection(db_name):
    """
    Asynchronously establish and return a connection to the PostgreSQL database.

    Returns:
        asyncpg connection object.
    """
    db_params = {
        'database': db_name,
        'user': os.getenv('DBUSER'),
        'password': os.getenv('PASSWORD'),
        'host': os.getenv('HOST'),
        'port': os.getenv('PORT')
    }

    try:
        conn = await asyncpg.connect(**db_params)
        logger.info("Connected to PostgreSQL database successfully.")
        return conn
    except Exception as e:
        logger.warning(f"Error connecting to PostgreSQL: {e}")
        return None

