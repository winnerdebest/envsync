"""Miscellaneous helpers for envsync."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict

from dotenv import dotenv_values
from rich.console import Console

from . import git_utils

console = Console()


def get_project_root() -> Path:
    """
    Return the root directory of the current Git project.

    Falls back to the current working directory if no Git repository is found.
    """
    root = git_utils.get_repo_root()
    return root or Path.cwd()


def load_env_file(path: Path) -> Dict[str, str]:
    """
    Load environment variables from a ``.env`` file into a dictionary.

    Missing files result in an empty dict.
    """
    path = Path(path)
    if not path.exists():
        return {}
    values = dotenv_values(path)
    # Filter out any None values that can appear for malformed lines.
    return {k: v for k, v in values.items() if v is not None}


def save_env_file(path: Path, data: Dict[str, str]) -> None:
    """
    Save key/value pairs to a ``.env``-style file.

    Existing files are overwritten.
    """
    path = Path(path)
    lines = [f"{key}={value}\n" for key, value in data.items()]
    path.write_text("".join(lines), encoding="utf8")


def print_error(msg: str) -> None:
    """
    Print an error message to stderr in a consistent format.
    """
    print(f"ERROR: {msg}", file=sys.stderr)


def print_info(msg: str) -> None:
    """Print an informational message using rich formatting."""
    console.print(f"[bold blue]{msg}[/bold blue]")


def print_success(msg: str) -> None:
    """Print a success message using rich formatting."""
    console.print(f"[bold green]{msg}[/bold green]")
