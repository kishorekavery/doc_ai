# logger.py
import logging
import os
from logging.handlers import TimedRotatingFileHandler
from rich.logging import RichHandler

LOG_DIR = "logs"
LOG_FILE = "app.log"
os.makedirs(LOG_DIR, exist_ok=True)

def get_logger(name: str = __name__) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)

    if logger.handlers:
        return logger  # Prevent duplicate handlers

    # -------- Rich Console Handler --------
    rich_handler = RichHandler(
        level=logging.DEBUG,
        rich_tracebacks=True,
        show_time=True,
        show_level=True,
        show_path=False
    )

    # -------- File Handler (for UI + audit) --------
    file_handler = TimedRotatingFileHandler(
        os.path.join(LOG_DIR, LOG_FILE),
        when='midnight',
        interval=1,
        backupCount=30,
        encoding="utf-8"
    )
    file_handler.suffix = "%Y-%m-%d"
    file_handler.setLevel(logging.INFO)

    # -------- Formatters --------
    file_formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(filename)s:%(lineno)d | %(funcName)s | %(message)s"
    )
    file_handler.setFormatter(file_formatter)

    # -------- Add handlers --------
    logger.addHandler(rich_handler)
    logger.addHandler(file_handler)

    return logger
