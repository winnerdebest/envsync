import typer
from rich.console import Console
from rich.table import Table
from typing import Optional
from pathlib import Path

# Import our stubs
from envsync import github, git_utils, encrypt, keychain, utils

app = typer.Typer(help="envsync: Sync encrypted .env files with GitHub")
console = Console()

@app.command()
def init(token: str = typer.Option(..., prompt=True, hide_input=True, help="GitHub Personal Access Token")):
    """
    Initialize envsync in the current repository.
    
    Steps:
    1. Check for git repo.
    2. Authenticate with GitHub.
    3. Generate encryption key.
    4. Store key in keychain.
    """
    console.print("[bold blue]Initializing envsync...[/bold blue]")
    
    if not git_utils.detect_git_repo():
        console.print("[red]Error: Not a git repository.[/red]")
        raise typer.Exit(code=1)

    if not github.login(token):
        console.print("[red]Error: GitHub login failed.[/red]")
        raise typer.Exit(code=1)

    repo_url = git_utils.get_remote_url()
    if not repo_url:
        console.print("[red]Error: Could not find remote URL.[/red]")
        raise typer.Exit(code=1)

    console.print(f"Detected repo: [green]{repo_url}[/green]")

    key = encrypt.generate_key()
    keychain.store_key(repo_url, key.decode())
    
    console.print("[bold green]✔ Envsync initialized successfully![/bold green]")
    console.print("Encryption key generated and stored directly in your keychain.")

@app.command()
def open():
    """
    Decrypts the .env.enc file to .env.
    """
    console.print("[bold blue]Opening environment...[/bold blue]")
    
    repo_url = git_utils.get_remote_url()
    key_str = keychain.get_key(repo_url)
    
    if not key_str:
        console.print("[red]Error: API key not found in keychain.[/red]")
        raise typer.Exit(code=1)
        
    utils.load_env_file(Path(".env.enc")) # Just a stub call for now
    encrypt.decrypt_file(Path(".env.enc"), Path(".env"), key_str.encode())
    
    console.print("[bold green]✔ .env file decrypted and ready![/bold green]")

@app.command()
def seal():
    """
    Encrypts the .env file to .env.enc and prepares it for commit.
    """
    console.print("[bold blue]Sealing environment...[/bold blue]")

    repo_url = git_utils.get_remote_url()
    key_str = keychain.get_key(repo_url)
    
    if not key_str:
        console.print("[red]Error: API key not found in keychain.[/red]")
        raise typer.Exit(code=1)

    utils.save_env_file(Path(".env"), {}) # Just a stub call
    encrypt.encrypt_file(Path(".env"), Path(".env.enc"), key_str.encode())
    
    console.print("[bold green]✔ .env encrypted to .env.enc![/bold green]")
    console.print("You can now `git add .env.enc` and commit.")

@app.command()
def status():
    """
    Shows the status of the environment files and sync.
    """
    table = Table(title="Envsync Status")
    table.add_column("Item", style="cyan")
    table.add_column("Status", style="magenta")

    # Mock status checks
    table.add_row("Git Repo", "✔ Detected")
    table.add_row("GitHub Auth", "✔ Logged In (Mock)")
    table.add_row(".env", "✔ Present")
    table.add_row(".env.enc", "✘ Missing")

    console.print(table)

if __name__ == "__main__":
    app()
