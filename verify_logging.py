
import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from rich.logging import RichHandler

# Define constants locally to mock the environment
LOG_DIR = "logs"
LOG_FILE = "app.log"
os.makedirs(LOG_DIR, exist_ok=True)

# --- COPY OF THE CONFIGURATION FROM src/config/log.py ---
def get_logger_replica(name: str = __name__) -> logging.Logger:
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
# --------------------------------------------------------

def verify_logging():
    print("1. Generating logs with REPLICATED config...")
    logger = get_logger_replica("verification_test")
    # Clean handlers to avoid duplication if run multiple times in same process (not issue here)
    
    logger.info("This is a verified rich log message")
    
    # Force flush
    for handler in logger.handlers:
        try:
            handler.flush()
        except:
            pass
        
    print("2. Inspecting log file...")
    path = os.path.join(LOG_DIR, LOG_FILE)
    if not os.path.exists(path):
        print(f"FAILED: Log file {path} not found.")
        return

    with open(path, "r") as f:
        content = f.read()
        lines = content.strip().split("\n")
        print(f"Log file has {len(lines)} lines.")
        last_line = lines[-1]
        print(f"Last line: {last_line}")
        
    if "verification_test" not in last_line:
        print("FAILED: Logger name not found in last line.")
        return

    # Check format: Timestamp | Level | Logger | Source | Func | Msg
    parts = last_line.split(" | ")
    if len(parts) == 6:
        print("SUCCESS: Log entry has 6 parts.")
        ts, level, logger_name, source, func, msg = parts 
        
        print(f"Parsed: Time={ts}, Level={level}, Logger={logger_name}, Source={source}, Func={func}, Msg={msg}")
        
        if func == "verify_logging":
            print("SUCCESS: Function name match.")
        else:
            print(f"FAILED: Function name mismatch. Got '{func}'")
        
        # In this standalone script, filename might be verify_logging.py
        if "verify_logging.py" in source:
            print("SUCCESS: Source file match.")
        else:
            print(f"FAILED: Source file mismatch. Got '{source}'")
    else:
        print(f"FAILED: Log entry has {len(parts)} parts, expected 6.")

if __name__ == "__main__":
    verify_logging()
