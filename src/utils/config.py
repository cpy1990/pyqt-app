"""
Configuration management utilities.

This module provides functions for loading, saving, and managing application configuration.
It handles configuration files, user preferences, and application settings.
"""

import json
import os
import logging
from typing import Any, Dict, Optional, Union

from utils.constants import CONFIG_DIR, APP_NAME, DEFAULT_ENCODING
from utils.common import setup_logging

logger = logging.getLogger(__name__)

class ConfigManager:
    """Manages application configuration settings."""
    
    def __init__(self, config_name: str = "settings"):
        """
        Initialize the configuration manager.
        
        Args:
            config_name: Name of the configuration file (without extension)
        """
        self.config_name = config_name
        self.config_path = os.path.join(CONFIG_DIR, f"{config_name}.json")
        self.config: Dict[str, Any] = {}
        self._ensure_config_dir()
        self.load()
    
    def _ensure_config_dir(self) -> None:
        """Ensure the configuration directory exists."""
        if not os.path.exists(CONFIG_DIR):
            os.makedirs(CONFIG_DIR, exist_ok=True)
            logger.info(f"Created configuration directory: {CONFIG_DIR}")
    
    def load(self) -> bool:
        """
        Load configuration from file.
        
        Returns:
            True if configuration was loaded successfully, False otherwise
        """
        try:
            if os.path.exists(self.config_path):
                with open(self.config_path, 'r', encoding=DEFAULT_ENCODING) as f:
                    self.config = json.load(f)
                logger.info(f"Configuration loaded from {self.config_path}")
                return True
            else:
                logger.info(f"Configuration file does not exist: {self.config_path}")
                self.config = self._default_config()
                self.save()
                return False
        except Exception as e:
            logger.error(f"Error loading configuration: {e}")
            self.config = self._default_config()
            return False
    
    def save(self) -> bool:
        """
        Save configuration to file.
        
        Returns:
            True if configuration was saved successfully, False otherwise
        """
        try:
            with open(self.config_path, 'w', encoding=DEFAULT_ENCODING) as f:
                json.dump(self.config, f, indent=4)
            logger.info(f"Configuration saved to {self.config_path}")
            return True
        except Exception as e:
            logger.error(f"Error saving configuration: {e}")
            return False
    
    def _default_config(self) -> Dict[str, Any]:
        """
        Get default configuration settings.
        
        Returns:
            Dictionary containing default configuration
        """
        return {
            "app": {
                "name": APP_NAME,
                "theme": "light",
                "language": "en",
                "first_run": True,
                "window": {
                    "maximized": False,
                    "width": 1200,
                    "height": 800,
                    "x": 100,
                    "y": 100
                }
            },
            "user": {
                "name": "",
                "email": "",
                "preferences": {
                    "auto_save": True,
                    "confirm_exit": True,
                    "show_tooltips": True
                }
            },
            "paths": {
                "last_import_dir": "",
                "last_export_dir": "",
                "recent_files": []
            },
            "features": {
                "cloud_sync_enabled": False,
                "analytics_enabled": False,
                "update_check_enabled": True
            },
            "advanced": {
                "debug_mode": False,
                "log_level": "INFO"
            }
        }
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        Get a configuration value.
        
        Args:
            key: Dot-separated path to the configuration value (e.g., 'app.theme')
            default: Default value to return if the key is not found
        
        Returns:
            Configuration value or default if not found
        """
        try:
            parts = key.split('.')
            value = self.config
            for part in parts:
                value = value[part]
            return value
        except (KeyError, TypeError):
            return default
    
    def set(self, key: str, value: Any, save: bool = True) -> bool:
        """
        Set a configuration value.
        
        Args:
            key: Dot-separated path to the configuration value (e.g., 'app.theme')
            value: Value to set
            save: Whether to save the configuration after setting the value
        
        Returns:
            True if the value was set successfully, False otherwise
        """
        try:
            parts = key.split('.')
            config = self.config
            for i, part in enumerate(parts[:-1]):
                if part not in config:
                    config[part] = {}
                config = config[part]
            config[parts[-1]] = value
            
            if save:
                return self.save()
            return True
        except Exception as e:
            logger.error(f"Error setting configuration value: {e}")
            return False
    
    def update(self, updates: Dict[str, Any], save: bool = True) -> bool:
        """
        Update multiple configuration values.
        
        Args:
            updates: Dictionary of key-value pairs to update
            save: Whether to save the configuration after updating
        
        Returns:
            True if the configuration was updated successfully, False otherwise
        """
        try:
            success = True
            for key, value in updates.items():
                if not self.set(key, value, save=False):
                    success = False
            
            if save and success:
                return self.save()
            return success
        except Exception as e:
            logger.error(f"Error updating configuration: {e}")
            return False
    
    def reset(self, save: bool = True) -> bool:
        """
        Reset configuration to defaults.
        
        Args:
            save: Whether to save the configuration after resetting
        
        Returns:
            True if the configuration was reset successfully, False otherwise
        """
        try:
            self.config = self._default_config()
            if save:
                return self.save()
            return True
        except Exception as e:
            logger.error(f"Error resetting configuration: {e}")
            return False
    
    def backup(self, backup_name: Optional[str] = None) -> bool:
        """
        Create a backup of the current configuration.
        
        Args:
            backup_name: Name of the backup file (without extension)
                         Defaults to "{config_name}_backup_{timestamp}"
        
        Returns:
            True if backup was created successfully, False otherwise
        """
        try:
            import time
            timestamp = int(time.time())
            backup_name = backup_name or f"{self.config_name}_backup_{timestamp}"
            backup_path = os.path.join(CONFIG_DIR, f"{backup_name}.json")
            
            with open(backup_path, 'w', encoding=DEFAULT_ENCODING) as f:
                json.dump(self.config, f, indent=4)
            
            logger.info(f"Configuration backup created: {backup_path}")
            return True
        except Exception as e:
            logger.error(f"Error creating configuration backup: {e}")
            return False
    
    def restore(self, backup_name: str) -> bool:
        """
        Restore configuration from a backup.
        
        Args:
            backup_name: Name of the backup file (without extension)
        
        Returns:
            True if configuration was restored successfully, False otherwise
        """
        try:
            backup_path = os.path.join(CONFIG_DIR, f"{backup_name}.json")
            
            if not os.path.exists(backup_path):
                logger.error(f"Backup file does not exist: {backup_path}")
                return False
            
            with open(backup_path, 'r', encoding=DEFAULT_ENCODING) as f:
                self.config = json.load(f)
            
            logger.info(f"Configuration restored from backup: {backup_path}")
            return self.save()
        except Exception as e:
            logger.error(f"Error restoring configuration from backup: {e}")
            return False


# Create a singleton instance
config_manager = ConfigManager()

# Function to get the global config manager instance
def get_config() -> ConfigManager:
    """
    Get the global configuration manager instance.
    
    Returns:
        Global ConfigManager instance
    """
    return config_manager 