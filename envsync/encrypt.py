"""Encryption helpers for envsync using python-age."""

from __future__ import annotations

import secrets
from pathlib import Path
from typing import Union

from age import ScryptRecipient, ScryptIdentity, encrypt_file, decrypt_file

PathLike = Union[str, Path]


def generate_key() -> str:
    """
    Generate a new random passphrase for age's scrypt-based encryption.

    The returned value is a URL-safe base64 string suitable for use as the
    passphrase in :class:`age.ScryptRecipient` / :class:`age.ScryptIdentity`.
    """
    # 32 bytes → 43-character URL-safe base64 string; plenty of entropy.
    return secrets.token_urlsafe(32)


def _coerce_root(repo_root: PathLike) -> Path:
    """Normalise *repo_root* into an absolute :class:`Path`."""
    return Path(repo_root).expanduser().resolve()


def encrypt_env(repo_root: PathLike, key: str) -> Path:
    """
    Encrypt the ``.env`` file in *repo_root* to ``.env.enc`` using python-age.

    Args:
        repo_root: Path to the Git repository root.
        key: Passphrase used with age's scrypt recipient.

    Returns:
        Path to the written ``.env.enc`` file.

    Raises:
        FileNotFoundError: If ``.env`` does not exist.
        RuntimeError: If encryption fails for any other reason.
    """
    root = _coerce_root(repo_root)
    env_path = root / ".env"

    if not env_path.exists():
        # Search recursively for a single `.env` file anywhere in the repo.
        candidates = list(root.rglob(".env"))
        if not candidates:
            raise FileNotFoundError(
                f"No .env file found under {root}. "
                "Create one (e.g. in the project root or a subfolder) and try again."
            )
        if len(candidates) > 1:
            joined = "\n  - ".join(str(p) for p in candidates)
            raise RuntimeError(
                "Multiple .env files found; envsync doesn't know which one to seal.\n"
                "Either keep a single .env or run envsync from a repo with only one .env.\n"
                f"Found:\n  - {joined}"
            )
        env_path = candidates[0]

    # Write .env.enc next to the discovered .env file.
    enc_path = env_path.with_name(env_path.name + ".enc")

    recipient = ScryptRecipient(key)
    try:
        with env_path.open("rb") as src, enc_path.open("wb") as dst:
            encrypt_file(src, dst, [recipient])
    except Exception as exc:  # pragma: no cover - defensive
        raise RuntimeError(f"Failed to encrypt .env: {exc}") from exc

    return enc_path


def decrypt_env(repo_root: PathLike, key: str) -> Path:
    """
    Decrypt the ``.env.enc`` file in *repo_root* back to ``.env``.

    Args:
        repo_root: Path to the Git repository root.
        key: Passphrase used with age's scrypt identity.

    Returns:
        Path to the written ``.env`` file.

    Raises:
        FileNotFoundError: If ``.env.enc`` does not exist.
        RuntimeError: If decryption fails (wrong key or corrupt file).
    """
    root = _coerce_root(repo_root)
    env_path = root / ".env"
    enc_path = root / ".env.enc"

    if not enc_path.exists():
        # Search recursively for a single `.env.enc` file.
        candidates = list(root.rglob(".env.enc"))
        if not candidates:
            raise FileNotFoundError(
                f"No .env.enc file found under {root}. "
                "Run `envsync seal` first to create one."
            )
        if len(candidates) > 1:
            joined = "\n  - ".join(str(p) for p in candidates)
            raise RuntimeError(
                "Multiple .env.enc files found; envsync doesn't know which one to open.\n"
                "Either keep a single .env.enc or decrypt manually.\n"
                f"Found:\n  - {joined}"
            )
        enc_path = candidates[0]
        # Decrypt back to `.env` in the same directory as `.env.enc`.
        env_path = enc_path.with_name(".env")

    identity = ScryptIdentity(key)
    try:
        with enc_path.open("rb") as src, env_path.open("wb") as dst:
            decrypt_file(src, dst, [identity])
    except Exception as exc:  # pragma: no cover - defensive
        raise RuntimeError(
            "Failed to decrypt .env.enc. Check that the key is correct and the "
            "file is not corrupted."
        ) from exc

    return env_path
