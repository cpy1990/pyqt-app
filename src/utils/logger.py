"""
Logging module for the application.

This module configures and provides logging functionality for the entire application.
It sets up file and console logging with proper formatting and rotation.
"""

import logging
import logging.handlers
import os
import sys
from datetime import datetime

from src.utils.constants import (
    LOG_DIR, LOG_FILE, LOG_FORMAT, LOG_LEVEL, 
    MAX_LOG_FILES, MAX_LOG_SIZE
)
from src.utils.config_manager import config_manager


class LoggerManager:
    """
    Logger manager for the application.
    
    Configures and provides access to loggers with proper handlers and formatting.
    Uses a singleton pattern to ensure only one instance exists.
    """
    
    _instance = None
    _initialized = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(LoggerManager, cls).__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Initialize the logger manager if not already initialized."""
        if self._initialized:
            return
            
        self.loggers = {}
        self._setup_root_logger()
        self._initialized = True
    
    def _setup_root_logger(self):
        """Set up the root logger with file and console handlers."""
        # Create log directory if it doesn't exist
        os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
        
        # Get the log level from config or use default
        log_level_name = config_manager.get("advanced", "log_level", LOG_LEVEL)
        log_level = getattr(logging, log_level_name, logging.INFO)
        
        # Configure root logger
        root_logger = logging.getLogger()
        root_logger.setLevel(log_level)
        
        # Remove any existing handlers
        for handler in root_logger.handlers[:]:
            root_logger.removeHandler(handler)
        
        # Create formatters
        file_formatter = logging.Formatter(LOG_FORMAT)
        console_formatter = logging.Formatter('%(levelname)s: %(message)s')
        
        # Create and add file handler with rotation
        file_handler = logging.handlers.RotatingFileHandler(
            LOG_FILE,
            maxBytes=MAX_LOG_SIZE,
            backupCount=MAX_LOG_FILES,
            encoding='utf-8'
        )
        file_handler.setFormatter(file_formatter)
        file_handler.setLevel(log_level)
        root_logger.addHandler(file_handler)
        
        # Create and add console handler
        console_handler = logging.StreamHandler(stream=sys.stdout)
        console_handler.setFormatter(console_formatter)
        console_handler.setLevel(log_level)
        root_logger.addHandler(console_handler)
        
        # Log the start of the application
        root_logger.info(f"Application logging started at {datetime.now().isoformat()}")
        root_logger.info(f"Log level set to {log_level_name}")
    
    def get_logger(self, name):
        """
        Get a logger with the specified name.
        
        Args:
            name: The name of the logger
            
        Returns:
            logging.Logger: The logger instance
        """
        if name not in self.loggers:
            logger = logging.getLogger(name)
            self.loggers[name] = logger
        
        return self.loggers[name]
    
    def set_log_level(self, level):
        """
        Set the log level for all handlers.
        
        Args:
            level: The log level to set (INFO, DEBUG, WARNING, ERROR, CRITICAL)
            
        Returns:
            bool: True if the log level was set, False otherwise
        """
        try:
            level_value = getattr(logging, level, None)
            if level_value is None:
                return False
                
            # Set level on root logger
            root_logger = logging.getLogger()
            root_logger.setLevel(level_value)
            
            # Set level on all handlers
            for handler in root_logger.handlers:
                handler.setLevel(level_value)
                
            # Update config
            config_manager.set_and_save("advanced", "log_level", level)
            
            return True
        except Exception as e:
            logging.error(f"Error setting log level: {str(e)}")
            return False


# Create the global logger manager instance
logger_manager = LoggerManager()


def get_logger(name=None):
    """
    Get a logger with the specified name.
    
    This is the main function to use throughout the application to get loggers.
    
    Args:
        name: The name of the logger, typically the module name
            If None, uses the caller's module name
            
    Returns:
        logging.Logger: The logger instance
    """
    if name is None:
        # Get the caller's module name if not provided
        import inspect
        frame = inspect.currentframe().f_back
        name = frame.f_globals['__name__']
    
    return logger_manager.get_logger(name)


# Export common logging functions for convenience
def debug(msg, *args, **kwargs):
    """Log a debug message to the root logger."""
    logging.debug(msg, *args, **kwargs)


def info(msg, *args, **kwargs):
    """Log an info message to the root logger."""
    logging.info(msg, *args, **kwargs)


def warning(msg, *args, **kwargs):
    """Log a warning message to the root logger."""
    logging.warning(msg, *args, **kwargs)


def error(msg, *args, **kwargs):
    """Log an error message to the root logger."""
    logging.error(msg, *args, **kwargs)


def critical(msg, *args, **kwargs):
    """Log a critical message to the root logger."""
    logging.critical(msg, *args, **kwargs)


def exception(msg, *args, **kwargs):
    """Log an exception message to the root logger."""
    logging.exception(msg, *args, **kwargs) 