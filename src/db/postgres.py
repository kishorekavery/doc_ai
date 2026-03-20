import asyncpg
import os
from src.config.log import get_logger
from src.config.settings import DB_USERNAME, DB_PASSWORD, DB_HOST, DB_PORT, ERROR_CODES, DB_NAME


logger = get_logger(__name__)

async def get_postgres_connection(db_name):
    """
    Asynchronously establish and return a connection to the PostgreSQL database.

    Returns:
        asyncpg connection object.
    """

    db_params = {
        'database': db_name or DB_NAME,
        'user': DB_USERNAME,
        'password': DB_PASSWORD,
        'host': DB_HOST,
        'port': DB_PORT
    }

_pool = None

async def get_db_pool():
    global _pool
    if _pool is None:
        db_params = {
            'database': DB_NAME,
            'user': DB_USERNAME,
            'password': DB_PASSWORD,
            'host': DB_HOST,
            'port': DB_PORT
        }
        try:
            _pool = await asyncpg.create_pool(**db_params, min_size=1, max_size=10)
            logger.info("PostgreSQL connection pool created.")
        except Exception as e:
            logger.error(f"Failed to create DB pool: {e}")
    return _pool

async def get_postgres_connection(db_name=None):
    """
    Asynchronously establish and return a connection to the PostgreSQL database.
    
    Returns:
        asyncpg connection object.
    """
    # Keep backward compatibility or just give a direct connection if needed,
    # but the pool is preferred for fast querying.
    db_params = {
        'database': db_name or DB_NAME,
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
        logger.warning(f"Error: {ERROR_CODES['ERR_DB_CONN']['message']} Error code: {ERROR_CODES['ERR_DB_CONN']['code']}")
        return None

