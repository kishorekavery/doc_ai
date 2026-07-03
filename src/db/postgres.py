import asyncpg

from src.config import get_logger, settings

logger = get_logger(__name__)


class Database:
    """Manages asyncpg connections and a shared connection pool."""

    def __init__(self) -> None:
        self._pool = None

    @staticmethod
    def _connection_params(db_name: str | None = None) -> dict:
        return {
            "database": db_name or settings.DB_NAME,
            "user": settings.DB_USERNAME,
            "password": settings.DB_PASSWORD,
            "host": settings.DB_HOST,
            "port": settings.DB_PORT,
        }

    async def get_pool(self):
        """Lazily create and return the shared connection pool."""
        if self._pool is None:
            try:
                self._pool = await asyncpg.create_pool(
                    **self._connection_params(), min_size=1, max_size=10
                )
                logger.info("PostgreSQL connection pool created.")
            except Exception as e:
                logger.error(f"Failed to create DB pool: {e}")
        return self._pool

    async def connect(self, db_name: str | None = None):
        """Establish and return a dedicated connection; the pool is preferred for fast querying."""
        try:
            conn = await asyncpg.connect(**self._connection_params(db_name))
            logger.info("Connected to PostgreSQL database successfully.")
            return conn
        except Exception:
            err = settings.ERROR_CODES["ERR_DB_CONN"]
            logger.warning(f"Error: {err['message']} Error code: {err['code']}")
            return None


database = Database()


async def get_db_pool():
    return await database.get_pool()


async def get_postgres_connection(db_name=None):
    return await database.connect(db_name)
