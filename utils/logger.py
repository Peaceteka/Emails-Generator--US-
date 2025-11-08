"""
Logging configuration and utilities for the email verification test system.
"""
import logging
import logging.handlers
import os
import sys
from typing import Optional, Dict, Any

from pythonjsonlogger import jsonlogger


class JsonFormatter(jsonlogger.JsonFormatter):
    """Custom JSON formatter that includes additional context in log records."""
    
    def add_fields(self, log_record: Dict[str, Any], record: logging.LogRecord, message_dict: Dict[str, Any]) -> None:
        """Add custom fields to the log record."""
        super().add_fields(log_record, record, message_dict)
        
        # Add additional context if available
        if not log_record.get('timestamp'):
            log_record['timestamp'] = record.created
        
        if not log_record.get('level'):
            log_record['level'] = record.levelname
        
        if not log_record.get('logger'):
            log_record['logger'] = record.name
        
        # Add process and thread info
        log_record['process'] = record.process
        log_record['thread'] = record.thread
        log_record['process_name'] = record.processName
        log_record['thread_name'] = record.threadName
        
        # Add source file and line number
        log_record['file'] = f"{record.filename}:{record.lineno}"
        log_record['function'] = record.funcName


def configure_logging(
    log_level: str = "INFO",
    log_file: Optional[str] = None,
    json_format: bool = False,
    log_rotation: bool = True,
) -> None:
    """
    Configure logging for the application.
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Path to the log file. If None, logs will be written to stderr
        json_format: Whether to use JSON formatting for logs
        log_rotation: Whether to enable log rotation (only applies if log_file is specified)
    """
    # Clear any existing handlers
    root_logger = logging.getLogger()
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Set the log level
    level = getattr(logging, log_level.upper(), logging.INFO)
    root_logger.setLevel(level)
    
    # Create formatter
    if json_format:
        formatter = JsonFormatter(
            '%(timestamp)s %(level)s %(name)s %(message)s',
            timestamp=True
        )
    else:
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
    
    # Create console handler
    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)
    
    # Create file handler if log_file is specified
    if log_file:
        # Create directory if it doesn't exist
        log_dir = os.path.dirname(log_file)
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir, exist_ok=True)
        
        if log_rotation:
            # Rotate logs daily, keep 7 days of logs
            file_handler = logging.handlers.TimedRotatingFileHandler(
                log_file,
                when='midnight',
                interval=1,
                backupCount=7,
                encoding='utf-8'
            )
            file_handler.suffix = '%Y-%m-%d.log'
        else:
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
        
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
    
    # Configure third-party loggers
    logging.getLogger('aiohttp').setLevel(logging.WARNING)
    logging.getLogger('asyncio').setLevel(logging.WARNING)
    logging.getLogger('urllib3').setLevel(logging.WARNING)


def get_logger(name: str = None) -> logging.Logger:
    """
    Get a logger with the given name.
    
    Args:
        name: Logger name. If None, returns the root logger.
    """
    return logging.getLogger(name)


def log_execution_time(logger: logging.Logger = None):
    """
    Decorator to log the execution time of a function.
    
    Args:
        logger: Logger to use. If None, a logger with the function's module name will be used.
    """
    def decorator(func):
        async def async_wrapper(*args, **kwargs):
            import time
            start_time = time.time()
            
            log = logger or get_logger(func.__module__)
            log.debug(f"Starting {func.__name__}")
            
            try:
                result = await func(*args, **kwargs)
                elapsed = time.time() - start_time
                log.debug(f"Completed {func.__name__} in {elapsed:.2f}s")
                return result
            except Exception as e:
                elapsed = time.time() - start_time
                log.error(
                    f"Error in {func.__name__} after {elapsed:.2f}s: {str(e)}",
                    exc_info=True
                )
                raise
        
        def sync_wrapper(*args, **kwargs):
            import time
            start_time = time.time()
            
            log = logger or get_logger(func.__module__)
            log.debug(f"Starting {func.__name__}")
            
            try:
                result = func(*args, **kwargs)
                elapsed = time.time() - start_time
                log.debug(f"Completed {func.__name__} in {elapsed:.2f}s")
                return result
            except Exception as e:
                elapsed = time.time() - start_time
                log.error(
                    f"Error in {func.__name__} after {elapsed:.2f}s: {str(e)}",
                    exc_info=True
                )
                raise
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    
    return decorator
