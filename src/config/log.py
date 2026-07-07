# logger.py
import logging
import os
from rich.logging import RichHandler

LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)


class DateRotatedFileHandler(logging.FileHandler):
    """Writes logs directly to app-YYYY-MM-DD.log and rotates dynamically on date change."""
    def __init__(self, log_dir, prefix="app", suffix="%Y-%m-%d", ext=".log", encoding="utf-8"):
        self.log_dir = log_dir
        self.prefix = prefix
        self.suffix = suffix
        self.ext = ext
        
        from datetime import datetime
        self.current_date = datetime.now().strftime(self.suffix)
        os.makedirs(self.log_dir, exist_ok=True)
        
        filename = os.path.join(self.log_dir, f"{self.prefix}-{self.current_date}{self.ext}")
        super().__init__(filename, encoding=encoding)

    def emit(self, record):
        from datetime import datetime
        now_date = datetime.now().strftime(self.suffix)
        if now_date != self.current_date:
            self.current_date = now_date
            self.close()
            self.baseFilename = os.path.abspath(
                os.path.join(self.log_dir, f"{self.prefix}-{self.current_date}{self.ext}")
            )
            self.stream = self._open()
        super().emit(record)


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

    # -------- File Handler --------
    file_handler = DateRotatedFileHandler(LOG_DIR, encoding="utf-8")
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
