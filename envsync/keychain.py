from typing import Optional

SERVICE_NAME = "envsync"

def store_key(repo_url: str, key: str):
    """
    Stores the encryption key in the system keychain.
    
    Args:
        repo_url: The repository URL (used as the account name).
        key: The encryption key to store.
        
    TODO: Implement keyring storage.
    """
    print(f"[STUB] Storing key for {repo_url} in keychain")

def get_key(repo_url: str) -> Optional[str]:
    """
    Retrieves the encryption key from the system keychain.
    
    Args:
        repo_url: The repository URL.
        
    Returns:
        The stored key or None if not found.
        
    TODO: Implement keyring retrieval.
    """
    print(f"[STUB] Retrieving key for {repo_url} from keychain")
    return "dummy_retrieved_key"

def delete_key(repo_url: str):
    """
    Deletes the encryption key from the system keychain.
    
    Args:
        repo_url: The repository URL.
        
    TODO: Implement keyring deletion.
    """
    print(f"[STUB] Deleting key for {repo_url} from keychain")
