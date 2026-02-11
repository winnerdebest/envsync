from pathlib import Path
from typing import Optional
import sys

def get_project_root() -> Path:
    """
    Returns the root directory of the current project.
    
    TODO: Implement logic to find the project root (e.g., look for .git or pyproject.toml).
    For now, returns the current working directory.
    """
    return Path.cwd()

def load_env_file(path: Path) -> dict:
    """
    Loads environment variables from a .env file.
    
    Args:
        path: Path to the .env file.
        
    Returns:
        Dictionary of environment variables.
        
    TODO: Implement loading logic using python-dotenv.
    """
    print(f"[STUB] Loading .env file from {path}")
    return {}

def save_env_file(path: Path, data: dict):
    """
    Saves environment variables to a .env file.
    
    Args:
        path: Path to the .env file.
        data: Dictionary of environment variables.
        
    TODO: Implement saving logic.
    """
    print(f"[STUB] Saving .env file to {path}")

def print_error(msg: str):
    """
    Prints an error message to stderr.
    """
    print(f"ERROR: {msg}", file=sys.stderr)
