import logging
from datetime import datetime

def init_logger(log_file="app.log"):
    """
    Configure the root logger with both file and console handlers.

    The logger is set to INFO level by default and uses a simple timestamped
    format. Logs are written to the provided file (UTF-8) and echoed to stdout.

    Args:
        log_file (str): Path to the log file. Defaults to "app.log".
    """
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            # File handler for persistent logs
            logging.FileHandler(log_file, encoding='utf-8'),
            # Stream handler for console output
            logging.StreamHandler()
        ]
    )

def log_message(message: str, level: str = "info"):
    """
    Log a message at the specified severity level.

    Supported levels: "info", "error", "warning", "debug". Any other value
    falls back to INFO.

    Args:
        message (str): The message to log.
        level (str): The severity level; defaults to "info".
    """
    if level == "info":
        logging.info(message)
    elif level == "error":
        logging.error(message)
    elif level == "warning":
        logging.warning(message)
    elif level == "debug":
        logging.debug(message)
    else:
        logging.info(message)
