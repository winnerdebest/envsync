"""Key management using the system keyring."""

from __future__ import annotations

from typing import Optional

import keyring
from keyring.errors import PasswordDeleteError

SERVICE_NAME = "envsync"


def store_key(repo_id: str, key: str) -> None:
    """
    Store an encryption key for a given repository identifier.

    Args:
        repo_id: Stable identifier for the repository (for example
            ``\"github:owner/repo\"``).
        key: The encryption key (passphrase) to store.
    """
    keyring.set_password(SERVICE_NAME, repo_id, key)


def retrieve_key(repo_id: str) -> Optional[str]:
    """
    Retrieve the encryption key for *repo_id* from the system keyring.

    Args:
        repo_id: Repository identifier used when storing the key.

    Returns:
        The stored key string, or ``None`` if no key is present.
    """
    return keyring.get_password(SERVICE_NAME, repo_id)


def delete_key(repo_id: str) -> None:
    """
    Remove the stored key for *repo_id* from the system keyring.

    Missing keys are silently ignored.
    """
    try:
        keyring.delete_password(SERVICE_NAME, repo_id)
    except PasswordDeleteError:
        # Nothing to delete.
        pass


# Backwards-compatible aliases -------------------------------------------------

def store_key_legacy(repo_url: str, key: str) -> None:  # pragma: no cover - compat
    """Legacy helper kept for older code that used a URL as identifier."""
    store_key(repo_url, key)


def get_key(repo_url: str) -> Optional[str]:  # pragma: no cover - compat
    """Alias to :func:`retrieve_key` for older stubs/imports."""
    return retrieve_key(repo_url)
