"""
Common utility functions and classes for the application.

This module provides shared functionality that can be used across different
parts of the application, including UI helpers, data processing utilities,
and common constants.
"""

import logging
import os
import sys
import time
import datetime
import traceback
import platform
from typing import Any, Dict, List, Optional, Tuple, Union

from PyQt5.QtCore import QSize, Qt, QUrl
from PyQt5.QtGui import QIcon, QPixmap, QDesktopServices
from PyQt5.QtWidgets import (
    QApplication, QMessageBox, QFileDialog, QWidget, 
    QLabel, QVBoxLayout, QHBoxLayout, QFrame, QPushButton
)

from utils.constants import (
    APP_NAME, 
    ICONS_DIR, 
    LOGS_DIR, 
    DEFAULT_ICON, 
    LOG_FORMAT, 
    DATE_FORMAT,
    DEFAULT_ENCODING
)

# Setup logging
def setup_logging(
    log_level: int = logging.INFO,
    log_to_console: bool = True,
    log_to_file: bool = True,
    log_filename: Optional[str] = None
) -> logging.Logger:
    """
    Configure application logging.
    
    Args:
        log_level: The logging level to use
        log_to_console: Whether to log to console
        log_to_file: Whether to log to file
        log_filename: Optional custom log filename
    
    Returns:
        Configured logger instance
    """
    # Create logs directory if it doesn't exist
    if log_to_file and not os.path.exists(LOGS_DIR):
        os.makedirs(LOGS_DIR, exist_ok=True)
    
    # Get the root logger
    logger = logging.getLogger()
    logger.setLevel(log_level)
    
    # Clear any existing handlers
    if logger.handlers:
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)
    
    # Create formatter
    formatter = logging.Formatter(LOG_FORMAT)
    
    # Add console handler if requested
    if log_to_console:
        console_handler = logging.StreamHandler(stream=sys.stdout)
        console_handler.setLevel(log_level)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
    
    # Add file handler if requested
    if log_to_file:
        if not log_filename:
            timestamp = datetime.datetime.now().strftime('%Y-%m-%d')
            log_filename = f"{APP_NAME.lower().replace(' ', '_')}_{timestamp}.log"
        
        log_file_path = os.path.join(LOGS_DIR, log_filename)
        file_handler = logging.FileHandler(log_file_path, encoding=DEFAULT_ENCODING)
        file_handler.setLevel(log_level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    
    return logger

# Resource helpers
def get_icon(icon_name: str, default: str = DEFAULT_ICON) -> QIcon:
    """
    Load an icon from the icons directory.
    
    Args:
        icon_name: Name of the icon file
        default: Default icon to use if the specified icon is not found
    
    Returns:
        QIcon instance
    """
    if not icon_name.endswith(('.png', '.svg', '.jpg', '.ico')):
        icon_name += '.png'  # Default to PNG if no extension specified
    
    icon_path = os.path.join(ICONS_DIR, icon_name)
    
    if os.path.exists(icon_path):
        return QIcon(icon_path)
    else:
        # Log missing icon but provide default
        logging.warning(f"Icon not found: {icon_path}, using default")
        default_path = os.path.join(ICONS_DIR, default)
        if os.path.exists(default_path):
            return QIcon(default_path)
        else:
            # Return empty icon if default not found
            return QIcon()

def get_pixmap(icon_name: str, size: QSize = QSize(32, 32)) -> QPixmap:
    """
    Load a pixmap from the icons directory.
    
    Args:
        icon_name: Name of the icon file
        size: Size of the pixmap
    
    Returns:
        QPixmap instance
    """
    icon = get_icon(icon_name)
    return icon.pixmap(size)

# Dialog helpers
def show_info_message(
    parent: Optional[QWidget], 
    title: str, 
    message: str
) -> None:
    """
    Show an information message box.
    
    Args:
        parent: Parent widget
        title: Dialog title
        message: Message text
    """
    QMessageBox.information(parent, title, message)

def show_warning_message(
    parent: Optional[QWidget], 
    title: str, 
    message: str
) -> None:
    """
    Show a warning message box.
    
    Args:
        parent: Parent widget
        title: Dialog title
        message: Message text
    """
    QMessageBox.warning(parent, title, message)

def show_error_message(
    parent: Optional[QWidget], 
    title: str, 
    message: str
) -> None:
    """
    Show an error message box.
    
    Args:
        parent: Parent widget
        title: Dialog title
        message: Message text
    """
    QMessageBox.critical(parent, title, message)

def show_question_message(
    parent: Optional[QWidget], 
    title: str, 
    message: str
) -> bool:
    """
    Show a question message box.
    
    Args:
        parent: Parent widget
        title: Dialog title
        message: Message text
    
    Returns:
        True if user clicked Yes, False otherwise
    """
    reply = QMessageBox.question(
        parent, title, message, 
        QMessageBox.Yes | QMessageBox.No, 
        QMessageBox.No
    )
    return reply == QMessageBox.Yes

def get_open_file_path(
    parent: Optional[QWidget], 
    title: str, 
    directory: str, 
    filter_str: str
) -> str:
    """
    Show a file open dialog.
    
    Args:
        parent: Parent widget
        title: Dialog title
        directory: Initial directory
        filter_str: File filters (e.g., "Images (*.png *.jpg);;All files (*)")
    
    Returns:
        Selected file path or empty string if canceled
    """
    options = QFileDialog.Options()
    file_path, _ = QFileDialog.getOpenFileName(
        parent, title, directory, filter_str, options=options
    )
    return file_path

def get_save_file_path(
    parent: Optional[QWidget], 
    title: str, 
    directory: str, 
    filter_str: str
) -> str:
    """
    Show a file save dialog.
    
    Args:
        parent: Parent widget
        title: Dialog title
        directory: Initial directory
        filter_str: File filters (e.g., "Images (*.png *.jpg);;All files (*)")
    
    Returns:
        Selected file path or empty string if canceled
    """
    options = QFileDialog.Options()
    file_path, _ = QFileDialog.getSaveFileName(
        parent, title, directory, filter_str, options=options
    )
    return file_path

def get_directory_path(
    parent: Optional[QWidget], 
    title: str, 
    directory: str
) -> str:
    """
    Show a directory selection dialog.
    
    Args:
        parent: Parent widget
        title: Dialog title
        directory: Initial directory
    
    Returns:
        Selected directory path or empty string if canceled
    """
    options = QFileDialog.Options() | QFileDialog.ShowDirsOnly | QFileDialog.DontResolveSymlinks
    return QFileDialog.getExistingDirectory(parent, title, directory, options=options)

# UI helpers
def create_separator() -> QFrame:
    """
    Create a horizontal separator line.
    
    Returns:
        QFrame configured as horizontal separator
    """
    separator = QFrame()
    separator.setFrameShape(QFrame.HLine)
    separator.setFrameShadow(QFrame.Sunken)
    return separator

def create_vertical_separator() -> QFrame:
    """
    Create a vertical separator line.
    
    Returns:
        QFrame configured as vertical separator
    """
    separator = QFrame()
    separator.setFrameShape(QFrame.VLine)
    separator.setFrameShadow(QFrame.Sunken)
    return separator

def create_h_spacer() -> QWidget:
    """
    Create a horizontal expanding spacer.
    
    Returns:
        Widget configured as a horizontal spacer
    """
    spacer = QWidget()
    spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
    return spacer

def create_v_spacer() -> QWidget:
    """
    Create a vertical expanding spacer.
    
    Returns:
        Widget configured as a vertical spacer
    """
    spacer = QWidget()
    spacer.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
    return spacer

# System helpers
def get_system_info() -> Dict[str, str]:
    """
    Get system information.
    
    Returns:
        Dictionary with system information
    """
    return {
        "os": platform.system(),
        "os_version": platform.version(),
        "python_version": platform.python_version(),
        "qt_version": QApplication.instance().applicationVersion(),
        "processor": platform.processor(),
        "machine": platform.machine(),
        "hostname": platform.node()
    }

def open_url(url: str) -> bool:
    """
    Open a URL in the default web browser.
    
    Args:
        url: URL to open
    
    Returns:
        True if the URL was opened successfully, False otherwise
    """
    return QDesktopServices.openUrl(QUrl(url))

def open_file(path: str) -> bool:
    """
    Open a file with the default application.
    
    Args:
        path: Path to the file
    
    Returns:
        True if the file was opened successfully, False otherwise
    """
    url = QUrl.fromLocalFile(path)
    return QDesktopServices.openUrl(url)

# Error handling
def format_exception(e: Exception) -> str:
    """
    Format an exception into a string.
    
    Args:
        e: Exception to format
    
    Returns:
        Formatted exception string
    """
    return "".join(traceback.format_exception(type(e), e, e.__traceback__))

def handle_exception(e: Exception, log_error: bool = True) -> str:
    """
    Handle an exception and optionally log it.
    
    Args:
        e: Exception to handle
        log_error: Whether to log the error
    
    Returns:
        Formatted error message
    """
    error_msg = str(e)
    details = format_exception(e)
    
    if log_error:
        logging.error(f"Exception: {error_msg}\n{details}")
    
    return error_msg

# Date and time helpers
def get_current_datetime_str(format_str: str = DATE_FORMAT) -> str:
    """
    Get the current datetime as a formatted string.
    
    Args:
        format_str: Datetime format string
    
    Returns:
        Formatted datetime string
    """
    return datetime.datetime.now().strftime(format_str)

def format_timestamp(timestamp: float, format_str: str = DATE_FORMAT) -> str:
    """
    Format a timestamp as a datetime string.
    
    Args:
        timestamp: Unix timestamp
        format_str: Datetime format string
    
    Returns:
        Formatted datetime string
    """
    return datetime.datetime.fromtimestamp(timestamp).strftime(format_str)

def parse_datetime(datetime_str: str, format_str: str = DATE_FORMAT) -> datetime.datetime:
    """
    Parse a datetime string into a datetime object.
    
    Args:
        datetime_str: Datetime string
        format_str: Datetime format string
    
    Returns:
        Datetime object
    """
    return datetime.datetime.strptime(datetime_str, format_str)

# File helpers
def read_text_file(file_path: str, encoding: str = DEFAULT_ENCODING) -> str:
    """
    Read a text file.
    
    Args:
        file_path: Path to the file
        encoding: File encoding
    
    Returns:
        File contents as string
    """
    try:
        with open(file_path, 'r', encoding=encoding) as f:
            return f.read()
    except Exception as e:
        logging.error(f"Error reading file {file_path}: {e}")
        raise

def write_text_file(file_path: str, content: str, encoding: str = DEFAULT_ENCODING) -> bool:
    """
    Write a text file.
    
    Args:
        file_path: Path to the file
        content: Content to write
        encoding: File encoding
    
    Returns:
        True if the file was written successfully, False otherwise
    """
    try:
        # Ensure directory exists
        directory = os.path.dirname(file_path)
        if directory and not os.path.exists(directory):
            os.makedirs(directory, exist_ok=True)
        
        with open(file_path, 'w', encoding=encoding) as f:
            f.write(content)
        return True
    except Exception as e:
        logging.error(f"Error writing file {file_path}: {e}")
        return False

def get_file_size(file_path: str) -> int:
    """
    Get the size of a file in bytes.
    
    Args:
        file_path: Path to the file
    
    Returns:
        File size in bytes
    """
    try:
        return os.path.getsize(file_path)
    except Exception as e:
        logging.error(f"Error getting file size for {file_path}: {e}")
        return 0

def format_file_size(size_bytes: int) -> str:
    """
    Format a file size in bytes to a human-readable string.
    
    Args:
        size_bytes: Size in bytes
    
    Returns:
        Human-readable size string (e.g., "1.2 MB")
    """
    if size_bytes < 1024:
        return f"{size_bytes} B"
    
    for unit in ['KB', 'MB', 'GB', 'TB']:
        size_bytes /= 1024.0
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
    
    return f"{size_bytes:.2f} PB"

# Performance monitoring
def measure_execution_time(func):
    """
    Decorator to measure function execution time.
    
    Args:
        func: Function to measure
    
    Returns:
        Wrapped function that logs execution time
    """
    def wrapper(*args, **kwargs):
        start_time = time.time()
        result = func(*args, **kwargs)
        end_time = time.time()
        execution_time = (end_time - start_time) * 1000  # Convert to milliseconds
        
        # Log execution time
        logging.debug(f"{func.__name__} executed in {execution_time:.2f} ms")
        
        return result
    
    return wrapper 