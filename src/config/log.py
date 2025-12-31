# # logger.py
# import logging
# import os
# from logging.handlers import RotatingFileHandler

# LOG_DIR = "logs"
# LOG_FILE = "app.log"
# os.makedirs(LOG_DIR, exist_ok=True)

# def get_logger(name: str = __name__) -> logging.Logger:
#     logger = logging.getLogger(name)
#     logger.setLevel(logging.DEBUG)  # Change to INFO in production

#     if not logger.handlers:
#         # Console handler
#         console_handler = logging.StreamHandler()
#         console_handler.setLevel(logging.DEBUG)
#         console_format = logging.Formatter('[%(levelname)s] %(asctime)s - %(name)s - %(message)s')
#         console_handler.setFormatter(console_format)

#         # File handler 
#         file_handler = RotatingFileHandler(
#             os.path.join(LOG_DIR, LOG_FILE),
#             maxBytes=5*1024*1024,  # 5MB
#             backupCount=5
#         )
#         file_handler.setLevel(logging.INFO)
#         file_format = logging.Formatter('%(asctime)s - %(levelname)s - %(name)s - %(message)s')
#         file_handler.setFormatter(file_format)

#         # Add handlers
#         logger.addHandler(console_handler)
#         logger.addHandler(file_handler)

#     return logger


# logger.py
import logging
import os
from logging.handlers import RotatingFileHandler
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
    file_handler = RotatingFileHandler(
        os.path.join(LOG_DIR, LOG_FILE),
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8"
    )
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
