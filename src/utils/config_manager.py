"""
Configuration manager for the application.

This module provides a centralized way to load, save, and access application
configuration values. It uses a singleton pattern to ensure only one instance
exists throughout the application.
"""

import os
import json
import copy
from pathlib import Path

from src.utils.constants import CONFIG_DIR, CONFIG_FILE, DEFAULT_CONFIG


class ConfigManager:
    """
    Configuration manager for the application.
    
    Provides methods to load, save, and access configuration values.
    Uses a singleton pattern to ensure only one instance exists.
    """
    
    _instance = None
    _initialized = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(ConfigManager, cls).__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Initialize the configuration manager if not already initialized."""
        if self._initialized:
            return
            
        self.config = copy.deepcopy(DEFAULT_CONFIG)
        self._load_config()
        self._initialized = True
    
    def _load_config(self):
        """Load configuration from file or create default configuration."""
        # Create config directory if it doesn't exist
        os.makedirs(CONFIG_DIR, exist_ok=True)
        
        # If config file exists, load it
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    user_config = json.load(f)
                
                # Merge user config with default config
                self._merge_configs(self.config, user_config)
            except Exception as e:
                print(f"Error loading config: {str(e)}")
                # In case of error, use default config
        
        # If config file doesn't exist, create it with default config
        else:
            self.save_config()
    
    def _merge_configs(self, target, source):
        """
        Recursively merge source dict into target dict.
        
        Args:
            target: The target dict to merge into
            source: The source dict to merge from
        """
        for key, value in source.items():
            if key in target and isinstance(target[key], dict) and isinstance(value, dict):
                self._merge_configs(target[key], value)
            else:
                target[key] = value
    
    def save_config(self):
        """Save current configuration to file."""
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=4)
            return True
        except Exception as e:
            print(f"Error saving config: {str(e)}")
            return False
    
    def get(self, section, key, default=None):
        """
        Get a configuration value.
        
        Args:
            section: The configuration section
            key: The configuration key
            default: The default value to return if the key is not found
            
        Returns:
            The configuration value or default if not found
        """
        if section in self.config and key in self.config[section]:
            return self.config[section][key]
        return default
    
    def set(self, section, key, value):
        """
        Set a configuration value.
        
        Args:
            section: The configuration section
            key: The configuration key
            value: The value to set
            
        Returns:
            bool: True if set successfully, False otherwise
        """
        if section not in self.config:
            self.config[section] = {}
        
        self.config[section][key] = value
        return True
    
    def set_and_save(self, section, key, value):
        """
        Set a configuration value and save the configuration.
        
        Args:
            section: The configuration section
            key: The configuration key
            value: The value to set
            
        Returns:
            bool: True if set and saved successfully, False otherwise
        """
        if self.set(section, key, value):
            return self.save_config()
        return False
    
    def get_all(self):
        """
        Get a copy of the entire configuration.
        
        Returns:
            dict: A copy of the configuration
        """
        return copy.deepcopy(self.config)
    
    def reset(self, section=None, key=None):
        """
        Reset configuration to default values.
        
        Args:
            section: The section to reset, or None for all
            key: The key to reset, or None for all in section
            
        Returns:
            bool: True if reset successfully, False otherwise
        """
        try:
            if section is None:
                # Reset all
                self.config = copy.deepcopy(DEFAULT_CONFIG)
            elif section in self.config:
                if key is None:
                    # Reset section
                    if section in DEFAULT_CONFIG:
                        self.config[section] = copy.deepcopy(DEFAULT_CONFIG[section])
                    else:
                        del self.config[section]
                elif key in self.config[section]:
                    # Reset key
                    if section in DEFAULT_CONFIG and key in DEFAULT_CONFIG[section]:
                        self.config[section][key] = DEFAULT_CONFIG[section][key]
                    else:
                        del self.config[section][key]
            
            return self.save_config()
        except Exception as e:
            print(f"Error resetting config: {str(e)}")
            return False


# Create the global config manager instance
config_manager = ConfigManager() 