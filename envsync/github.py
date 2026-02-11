"""
GitHub integration helpers for envsync.

This module provides:
* OAuth device flow to obtain a GitHub access token.
* Helper to validate a token.
* Helper to verify that the current user can access a repository.
* Helper to get or create a repo-specific encryption key.
"""

from __future__ import annotations

import os
import time
from typing import Optional, Tuple

import requests
import webbrowser
import keyring

try:
    import pyperclip
except ImportError:  # pragma: no cover - optional dependency
    pyperclip = None

from . import git_utils, keychain, encrypt

GITHUB_API_BASE = "https://api.github.com"
DEVICE_CODE_URL = "https://github.com/login/device/code"
ACCESS_TOKEN_URL = "https://github.com/login/oauth/access_token"

# Token caching constants
TOKEN_SERVICE = "envsync-github"
TOKEN_ACCOUNT = "oauth-token"


def get_cached_token() -> Optional[str]:
    """
    Retrieve cached GitHub token from keychain.

    Returns:
        Valid token if cached and still valid, ``None`` otherwise.
    """
    try:
        token = keyring.get_password(TOKEN_SERVICE, TOKEN_ACCOUNT)
        if token and login(token):
            return token
        # Token expired or invalid, delete it.
        if token:
            try:
                keyring.delete_password(TOKEN_SERVICE, TOKEN_ACCOUNT)
            except Exception:
                pass
    except Exception:
        pass
    return None


def cache_token(token: str) -> None:
    """Store GitHub token in keychain for reuse."""
    try:
        keyring.set_password(TOKEN_SERVICE, TOKEN_ACCOUNT, token)
    except Exception:
        # Caching is optional; ignore failures.
        pass


def _get_client_id() -> str:
    """
    Return the GitHub OAuth client ID used for the device flow.

    Uses the official envsync OAuth app by default. Can be overridden
    by setting ENVSYNC_GITHUB_CLIENT_ID environment variable (useful
    for development/testing with your own OAuth app).
    """
    # This allows for override for dev testing (for dev/testing)
    client_id = os.getenv("ENVSYNC_GITHUB_CLIENT_ID")
    
    # Use official envsync OAuth app as default
    if not client_id:
        client_id = "Ov23liEkE4CH9E1gNpuu"
    
    return client_id


def device_flow_login(scopes: Optional[list[str]] = None) -> str:
    """
    Perform the GitHub OAuth device flow with improved UX.

    Features:
    - Checks for cached token first
    - Auto-opens browser
    - Copies code to clipboard
    - Caches token for future use
    - Better visual feedback

    Args:
        scopes: Optional list of OAuth scopes to request. Defaults to
            ``[\"repo\", \"gist\"]`` for repository and gist access.

    Returns:
        A GitHub access token string.

    Raises:
        RuntimeError: If the flow fails or the user denies access.
        requests.RequestException: If a network error occurs.
    """
    # Check for cached token first.
    cached = get_cached_token()
    if cached:
        print("✅ Using cached GitHub credentials")
        return cached

    if scopes is None:
        scopes = ["repo", "gist"]

    client_id = _get_client_id()

    # Step 1: obtain a device code and user code.
    resp = requests.post(
        DEVICE_CODE_URL,
        data={"client_id": client_id, "scope": " ".join(scopes)},
        headers={"Accept": "application/json"},
        timeout=10,
    )
    resp.raise_for_status()
    data = resp.json()

    device_code = data["device_code"]
    user_code = data["user_code"]
    verification_uri = data["verification_uri"]
    expires_in = data.get("expires_in", 900)
    interval = data.get("interval", 5)

    # Improved UX: auto-open browser and copy code.
    print("\n🔐 Opening GitHub authorization in your browser...")
    print(f"📋 Verification code: {user_code}")

    # Try to copy code to clipboard.
    if pyperclip:
        try:
            pyperclip.copy(user_code)
            print("   ✓ Code copied to clipboard (just paste when prompted!)")
        except Exception:
            print("   (Copy this code manually if needed)")
    else:
        print("   (Copy this code manually)")

    # Try to open browser automatically.
    try:
        webbrowser.open(verification_uri)
        print(f"   ✓ Browser opened to {verification_uri}")
    except Exception:
        print(f"   Please visit: {verification_uri}")

    print("\n⏳ Waiting for authorization...")

    # Step 2: poll for an access token.
    deadline = time.time() + expires_in
    payload = {
        "client_id": client_id,
        "device_code": device_code,
        "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
    }

    while time.time() < deadline:
        time.sleep(interval)
        token_resp = requests.post(
            ACCESS_TOKEN_URL,
            data=payload,
            headers={"Accept": "application/json"},
            timeout=10,
        )
        token_resp.raise_for_status()
        body = token_resp.json()

        if "error" in body:
            error = body["error"]
            if error == "authorization_pending":
                # User has not yet approved; keep polling.
                continue
            if error == "slow_down":
                # GitHub asks us to poll less frequently.
                interval += 5
                continue
            if error in {"expired_token", "access_denied"}:
                raise RuntimeError(f"GitHub device flow failed: {error}")
            raise RuntimeError(f"GitHub device flow error: {error}")

        access_token = body.get("access_token")
        if access_token:
            print("✅ Authorization successful!\n")
            # Cache the token for future use.
            cache_token(access_token)
            return access_token

    raise RuntimeError("GitHub device flow timed out before authorization completed.")


def login(token: str) -> bool:
    """
    Verify that a GitHub token is valid by calling the ``/user`` endpoint.

    Args:
        token: GitHub Personal Access Token.

    Returns:
        ``True`` if login is successful, ``False`` otherwise.
    """
    headers = {
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github+json",
    }
    try:
        resp = requests.get(f"{GITHUB_API_BASE}/user", headers=headers, timeout=10)
    except requests.RequestException:
        return False

    return resp.status_code == 200


def _get_repo_owner_and_name(repo_url: str) -> Optional[Tuple[str, str]]:
    """
    Parse the repository owner and name from a Git remote URL.

    This delegates to :func:`envsync.git_utils.parse_github_repo` and simply
    re-exposes it locally to keep GitHub-specific helpers in one place.
    """
    return git_utils.parse_github_repo(repo_url)


def check_repo_access(token: str, repo_url: str) -> bool:
    """
    Check whether the authenticated user has write access to the repository.

    This requires that the token has at least ``repo`` scope. The function
    returns ``True`` when the user is an owner or collaborator with push
    access; otherwise ``False``.

    Args:
        token: GitHub access token.
        repo_url: Git repository remote URL.

    Returns:
        Boolean indicating whether the user has write access.
    """
    parsed = _get_repo_owner_and_name(repo_url)
    if not parsed:
        return False
    owner, name = parsed

    headers = {
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github+json",
    }
    try:
        resp = requests.get(
            f"{GITHUB_API_BASE}/repos/{owner}/{name}", headers=headers, timeout=10
        )
    except requests.RequestException:
        return False

    if resp.status_code != 200:
        return False

    data = resp.json()
    permissions = data.get("permissions") or {}
    return bool(permissions.get("push") or permissions.get("admin"))


def get_or_create_repo_key(repo_url: str) -> str:
    """
    Retrieve (or create) a repo-specific encryption key.

    The key is generated using :func:`envsync.encrypt.generate_key` and stored
    securely in the system keychain via :mod:`envsync.keychain`. The key is
    later used with python-age's scrypt-based encryption to protect the
    ``.env`` file for this repository.

    Args:
        repo_url: Git repository remote URL.

    Returns:
        The repo-specific encryption key as a string.
    """
    parsed = _get_repo_owner_and_name(repo_url)
    if not parsed:
        raise RuntimeError(f"Unrecognised GitHub URL format: {repo_url}")
    owner, name = parsed
    repo_id = f"github:{owner}/{name}"

    existing = keychain.retrieve_key(repo_id)
    if existing:
        return existing

    # Generate a new random key and store it.
    new_key = encrypt.generate_key()
    keychain.store_key(repo_id, new_key)
    return new_key


def create_private_gist(token: str, repo_id: str, key: str) -> str:
    """
    Create a private Gist to store the encryption key.

    Args:
        token: GitHub access token.
        repo_id: Repository identifier (e.g., ``\"github:owner/repo\"``).
        key: Encryption key to store.

    Returns:
        Gist ID string.
    """
    headers = {
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github+json",
    }

    payload = {
        "description": f"envsync encryption key for {repo_id}",
        "public": False,
        "files": {"envsync.key": {"content": key}},
    }

    resp = requests.post(
        f"{GITHUB_API_BASE}/gists",
        headers=headers,
        json=payload,
        timeout=10,
    )
    resp.raise_for_status()

    return resp.json()["id"]


def get_key_from_gist(token: str, gist_id: str) -> str:
    """
    Retrieve encryption key from a private Gist.

    Args:
        token: GitHub access token.
        gist_id: The Gist ID containing the key.

    Returns:
        The encryption key string.
    """
    headers = {
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github+json",
    }

    resp = requests.get(
        f"{GITHUB_API_BASE}/gists/{gist_id}",
        headers=headers,
        timeout=10,
    )
    resp.raise_for_status()

    data = resp.json()
    return data["files"]["envsync.key"]["content"]
