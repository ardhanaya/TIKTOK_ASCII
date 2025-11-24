"""
utils.py - Common Utilities for ASCII Art Tools

This module provides shared functionality for the ASCII art generator and viewer:
- Configuration loading from YAML files
- Project path management
- Error handling for configuration issues

The utilities are used by both img2ascii.py and ascii_viewer.py to maintain
consistent settings and behavior across the application.

Configuration is loaded from config.yml in the project root and includes
settings for image processing, HTML output, and viewer behavior.
"""
import os
import yaml
from typing import Dict, Any

def get_project_root() -> str:
    """Get the absolute path to the project root directory.
    
    This function is used to ensure consistent path resolution across
    different modules and operating systems.
    
    Returns:
        str: The absolute path to the project root directory.
    """
    return os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

def load_config() -> Dict[str, Any]:
    """Load configuration from the project's config.yml file.
    
    Attempts to load and parse the configuration file, providing default
    values if the file is missing or invalid.
    
    Returns:
        dict: Configuration dictionary with settings for:
            - image: ASCII art generation settings
            - html: HTML output styling and behavior
            - viewer: Window and display settings
            
    Note:
        If the configuration file is missing or invalid, this function
        will return an empty dictionary, allowing the application to
        use default values defined in the modules.
    """
    config_path = os.path.join(get_project_root(), "config.yml")
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        print(f"⚠️ Configuration file not found: {config_path}")
        return {}
    except yaml.YAMLError as e:
        print(f"⚠️ Error parsing configuration file: {e}")
        return {}