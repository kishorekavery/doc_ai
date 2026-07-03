from .log import get_logger
from .settings import Settings, settings

__all__ = ["get_logger", "Settings", "settings"]


def __getattr__(name: str):
    """Backward compatibility: `from src.config import DB_NAME`, `TOP_K`, etc."""
    return getattr(settings, name)
