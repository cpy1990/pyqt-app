"""
File utilities for the application.

This module provides common file-related operations used throughout the application.
"""

import os
import json
import shutil
import hashlib
from pathlib import Path
import logging

from src.utils.constants import DEFAULT_CONFIG
from src.utils.logger import get_logger

logger = get_logger(__name__)


def ensure_dir(directory):
    """
    Ensure a directory exists, creating it if necessary.
    
    Args:
        directory: The directory path to ensure exists
        
    Returns:
        bool: True if the directory exists or was created, False on error
    """
    try:
        os.makedirs(directory, exist_ok=True)
        return True
    except Exception as e:
        logger.error(f"Failed to create directory {directory}: {str(e)}")
        return False


def read_json_file(file_path, default=None):
    """
    Read and parse a JSON file.
    
    Args:
        file_path: Path to the JSON file
        default: Default value to return if the file cannot be read or parsed
        
    Returns:
        The parsed JSON data or the default value on error
    """
    try:
        if not os.path.exists(file_path):
            return default
            
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Failed to read JSON file {file_path}: {str(e)}")
        return default


def write_json_file(file_path, data, indent=4):
    """
    Write data to a JSON file.
    
    Args:
        file_path: Path to the JSON file
        data: Data to write
        indent: JSON indentation level
        
    Returns:
        bool: True if the file was written successfully, False on error
    """
    try:
        # Create directory if it doesn't exist
        ensure_dir(os.path.dirname(file_path))
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=indent)
        return True
    except Exception as e:
        logger.error(f"Failed to write JSON file {file_path}: {str(e)}")
        return False


def safe_delete_file(file_path):
    """
    Safely delete a file if it exists.
    
    Args:
        file_path: Path to the file to delete
        
    Returns:
        bool: True if the file was deleted or didn't exist, False on error
    """
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
        return True
    except Exception as e:
        logger.error(f"Failed to delete file {file_path}: {str(e)}")
        return False


def compute_file_hash(file_path, algorithm="sha256"):
    """
    Compute the hash of a file.
    
    Args:
        file_path: Path to the file
        algorithm: Hash algorithm to use
        
    Returns:
        str: The hex digest of the file hash, or None on error
    """
    try:
        if not os.path.exists(file_path):
            return None
            
        hasher = hashlib.new(algorithm)
        
        with open(file_path, 'rb') as f:
            # Read the file in chunks to avoid loading large files into memory
            for chunk in iter(lambda: f.read(4096), b''):
                hasher.update(chunk)
                
        return hasher.hexdigest()
    except Exception as e:
        logger.error(f"Failed to compute hash for {file_path}: {str(e)}")
        return None


def get_file_size(file_path, human_readable=False):
    """
    Get the size of a file.
    
    Args:
        file_path: Path to the file
        human_readable: Whether to return the size in a human-readable format
        
    Returns:
        int or str: The file size in bytes or a human-readable string
    """
    try:
        if not os.path.exists(file_path):
            return 0 if not human_readable else "0 B"
            
        size = os.path.getsize(file_path)
        
        if not human_readable:
            return size
            
        # Convert to human-readable format
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024 or unit == 'TB':
                return f"{size:.2f} {unit}"
            size /= 1024
    except Exception as e:
        logger.error(f"Failed to get size for {file_path}: {str(e)}")
        return 0 if not human_readable else "0 B"


def copy_file(source, destination, overwrite=True):
    """
    Copy a file from source to destination.
    
    Args:
        source: Source file path
        destination: Destination file path
        overwrite: Whether to overwrite the destination if it exists
        
    Returns:
        bool: True if the file was copied successfully, False on error
    """
    try:
        if not os.path.exists(source):
            logger.error(f"Source file does not exist: {source}")
            return False
            
        if os.path.exists(destination) and not overwrite:
            logger.warning(f"Destination file exists and overwrite is False: {destination}")
            return False
            
        # Create destination directory if it doesn't exist
        ensure_dir(os.path.dirname(destination))
        
        shutil.copy2(source, destination)
        return True
    except Exception as e:
        logger.error(f"Failed to copy file from {source} to {destination}: {str(e)}")
        return False


def get_file_extension(file_path):
    """
    Get the extension of a file.
    
    Args:
        file_path: Path to the file
        
    Returns:
        str: The file extension (lowercase, without the dot)
    """
    return os.path.splitext(file_path)[1].lower().lstrip('.')


def is_valid_file_type(file_path, allowed_extensions):
    """
    Check if a file has one of the allowed extensions.
    
    Args:
        file_path: Path to the file
        allowed_extensions: List of allowed extensions (without the dot)
        
    Returns:
        bool: True if the file has an allowed extension, False otherwise
    """
    extension = get_file_extension(file_path)
    return extension.lower() in [ext.lower().lstrip('.') for ext in allowed_extensions]


def list_files(directory, pattern=None, recursive=False):
    """
    List files in a directory, optionally matching a pattern.
    
    Args:
        directory: Directory to list files from
        pattern: Glob pattern to match (e.g., "*.txt")
        recursive: Whether to search recursively
        
    Returns:
        list: List of file paths
    """
    try:
        if not os.path.exists(directory) or not os.path.isdir(directory):
            return []
            
        path = Path(directory)
        
        if pattern:
            if recursive:
                return [str(p) for p in path.glob(f"**/{pattern}") if p.is_file()]
            else:
                return [str(p) for p in path.glob(pattern) if p.is_file()]
        else:
            if recursive:
                return [str(p) for p in path.glob("**/*") if p.is_file()]
            else:
                return [str(p) for p in path.iterdir() if p.is_file()]
    except Exception as e:
        logger.error(f"Failed to list files in {directory}: {str(e)}")
        return [] 