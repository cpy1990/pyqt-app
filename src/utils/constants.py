"""
Application constants.

This module contains constant values used throughout the application,
including paths, configuration defaults, and other static values.
"""

import os
import logging
import sys
from pathlib import Path

# Application metadata
APP_NAME = "PyQt App"
APP_VERSION = "1.0.0"
APP_AUTHOR = "Developer"
APP_DESCRIPTION = "A PyQt-based application"
APP_WEBSITE = "https://example.com"

# Determine if we're running in a PyInstaller bundle
# This helps us decide where to store resources
IS_FROZEN = getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS')

# Paths
# Base directories - 考虑PyInstaller打包环境
if IS_FROZEN:
    # PyInstaller环境
    ROOT_DIR = sys._MEIPASS
    SRC_DIR = os.path.join(ROOT_DIR, "src")
    RESOURCES_DIR = os.path.join(ROOT_DIR, "resources")
else:
    # 开发环境
    ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    SRC_DIR = os.path.join(ROOT_DIR, "src")
    RESOURCES_DIR = os.path.join(ROOT_DIR, "resources")

USER_DATA_DIR = os.path.expanduser(os.path.join("~", ".pyqt-app"))

# Application resources
# For files that need to persist, we use USER_DATA_DIR
LIBRARY_FILES_DIR = os.path.join(USER_DATA_DIR, "library_files")
LIBRARY_DATA_FILE = os.path.join(USER_DATA_DIR, "library_data.json")
# For static resources, we still use RESOURCES_DIR
ICONS_DIR = os.path.join(RESOURCES_DIR, "icons")
DEFAULT_ICON = "default_icon.png"

# Ensure user data directory exists
os.makedirs(USER_DATA_DIR, exist_ok=True)
# Ensure library files directory exists
os.makedirs(LIBRARY_FILES_DIR, exist_ok=True)

# Configuration
CONFIG_DIR = os.path.join(USER_DATA_DIR, "config")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")
DEFAULT_CONFIG = {
    "general": {
        "theme": "system",
        "language": "en",
        "check_updates": True,
        "recent_files": [],
        "max_recent_files": 10
    },
    "display": {
        "font_family": "Arial",
        "font_size": 12,
        "show_toolbar": True,
        "show_statusbar": True
    },
    "paths": {
        "default_save_path": os.path.expanduser("~/Documents"),
        "default_export_path": os.path.expanduser("~/Documents"),
        "user_templates_path": os.path.join(USER_DATA_DIR, "templates"),
        "library_files_dir": LIBRARY_FILES_DIR,
        "library_data_file": LIBRARY_DATA_FILE
    },
    "advanced": {
        "log_level": "INFO",
        "auto_save": True,
        "auto_save_interval": 300,  # seconds
        "max_undo_steps": 50
    }
}

# Logging
LOG_DIR = os.path.join(USER_DATA_DIR, "logs")
LOG_FILE = os.path.join(LOG_DIR, "app.log")
LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
MAX_LOG_SIZE = 5 * 1024 * 1024  # 5 MB
MAX_LOG_FILES = 5
DEFAULT_ENCODING = "utf-8"

# UI
UI_DEFAULT_WINDOW_WIDTH = 1024
UI_DEFAULT_WINDOW_HEIGHT = 768
UI_MIN_WINDOW_WIDTH = 800
UI_MIN_WINDOW_HEIGHT = 600
UI_SPACING = 10
UI_MARGIN = 10
UI_ICON_SIZE = 24
UI_BUTTON_HEIGHT = 30
UI_LINE_EDIT_HEIGHT = 30
UI_COMBOBOX_HEIGHT = 30

# Colors
COLOR_PRIMARY = "#3498db"
COLOR_SECONDARY = "#2ecc71"
COLOR_ACCENT = "#e74c3c"
COLOR_BACKGROUND = "#ffffff"
COLOR_TEXT = "#2c3e50"
COLOR_LIGHT_TEXT = "#7f8c8d"
COLOR_LIGHT_BACKGROUND = "#ecf0f1"
COLOR_DARK_BACKGROUND = "#34495e"

# File filters
FILE_FILTER_ALL = "All Files (*.*)"
FILE_FILTER_TEXT = "Text Files (*.txt)"
FILE_FILTER_CSV = "CSV Files (*.csv)"
FILE_FILTER_JSON = "JSON Files (*.json)"
FILE_FILTER_EXCEL = "Excel Files (*.xlsx *.xls)"

# Time formats
TIME_FORMAT_DEFAULT = "%Y-%m-%d %H:%M:%S"
TIME_FORMAT_SHORT = "%m/%d/%Y"
TIME_FORMAT_ISO = "%Y-%m-%dT%H:%M:%S"
DATE_FORMAT = "%Y-%m-%d"

# Network
NETWORK_TIMEOUT = 30  # seconds
NETWORK_MAX_RETRIES = 3
NETWORK_USER_AGENT = f"{APP_NAME}/{APP_VERSION}"

# Performance
PERFORMANCE_THREAD_POOL_SIZE = max(os.cpu_count() - 1, 1)  # Number of CPU cores minus 1
PERFORMANCE_MAX_MEMORY_USAGE = 512 * 1024 * 1024  # 512 MB

# Feature flags
FEATURE_EXPERIMENTAL = False
FEATURE_BETA_TOOLS = False

# Development/Debug flags
DEBUG_MODE = os.environ.get("APP_DEBUG", "").lower() in ("true", "1", "yes") 