"""Git-related helper utilities for envsync."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Optional, Tuple
from urllib.parse import urlparse


def is_git_repo(path: Optional[Path] = None) -> bool:
    """
    Return ``True`` if *path* is inside a Git repository.

    The function walks up from *path* (or the current working directory)
    looking for a ``.git`` directory or file. This is fast, does not require
    the ``git`` executable, and works on all platforms.
    """
    return get_repo_root(path) is not None


def detect_git_repo(path: Optional[Path] = None) -> bool:
    """
    Backwards-compatible alias for :func:`is_git_repo`.

    Kept for older code/tests that still call ``detect_git_repo``.
    """
    return is_git_repo(path)


def get_repo_root(path: Optional[Path] = None) -> Optional[Path]:
    """
    Return the root directory of the current Git repository.

    Args:
        path: Optional starting path. Defaults to the current working
            directory.

    Returns:
        The absolute path to the repository root, or ``None`` if the path is
        not inside a Git repository.
    """
    if path is None:
        path = Path.cwd()
    else:
        path = Path(path)

    path = path.resolve()
    for candidate in (path, *path.parents):
        git_dir = candidate / ".git"
        if git_dir.exists():
            return candidate
    return None


def get_remote_url() -> Optional[str]:
    """
    Return the HTTPS ``origin`` remote URL for the current repository.

    The function calls ``git config --get remote.origin.url`` and normalises
    SSH-style URLs (e.g. ``git@github.com:owner/repo.git``) into their HTTPS
    equivalent (``https://github.com/owner/repo.git``).

    Returns:
        The remote URL as a string, or ``None`` if it cannot be determined.
    """
    try:
        result = subprocess.run(
            ["git", "config", "--get", "remote.origin.url"],
            check=True,
            capture_output=True,
            text=True,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None

    raw_url = result.stdout.strip()
    if not raw_url:
        return None

    return _normalise_remote_url(raw_url)


def _normalise_remote_url(url: str) -> str:
    """
    Normalise a Git remote URL to HTTPS form where possible.

    SSH-style URLs like ``git@github.com:owner/repo.git`` are converted to
    ``https://github.com/owner/repo.git``. HTTP(S) URLs are returned
    unchanged.
    """
    if url.startswith(("http://", "https://")):
        return url

    # Typical SSH form: git@github.com:owner/repo.git
    if url.startswith("git@") and ":" in url:
        user_host, path = url.split(":", 1)
        host = user_host.split("@", 1)[1]
        return f"https://{host}/{path}"

    return url


def parse_github_repo(url: str) -> Optional[Tuple[str, str]]:
    """
    Parse a GitHub repository URL into ``(owner, repo_name)``.

    Supports both HTTPS and SSH Git remotes. The trailing ``.git`` suffix is
    stripped if present.

    Examples:
        * ``https://github.com/user/project.git`` → (\"user\", \"project\")
        * ``git@github.com:user/project.git`` → (\"user\", \"project\")

    Args:
        url: The remote URL.

    Returns:
        A ``(owner, repo_name)`` tuple, or ``None`` if the URL does not look
        like a GitHub repository.
    """
    if url.startswith("git@"):
        # SSH style: git@github.com:owner/repo(.git)
        try:
            _, rest = url.split(":", 1)
        except ValueError:
            return None
        path = rest.lstrip("/")
        host_part = url.split("@", 1)[1].split(":", 1)[0]
        if "github.com" not in host_part:
            return None
    else:
        parsed = urlparse(url)
        if "github.com" not in parsed.netloc:
            return None
        path = parsed.path.lstrip("/")

    parts = [p for p in path.split("/") if p]
    if len(parts) < 2:
        return None

    owner, repo = parts[0], parts[1]
    if repo.endswith(".git"):
        repo = repo[:-4]

    return owner, repo
