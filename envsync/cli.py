import json
import typer
from rich.console import Console
from rich.table import Table
from pathlib import Path

from envsync import github, git_utils, encrypt, keychain, utils

app = typer.Typer(help="envsync: Sync encrypted .env files with GitHub")
console = Console()


def _get_repo_id(repo_url: str) -> str:
    """
    Build a stable repository identifier used as keychain account name.

    For GitHub URLs this is ``\"github:owner/repo\"``; otherwise the raw URL.
    """
    parsed = git_utils.parse_github_repo(repo_url)
    if parsed:
        owner, name = parsed
        return f"github:{owner}/{name}"
    return repo_url


@app.command()
def init() -> None:
    """
    Initialize envsync in the current repository.

    Steps:
    1. Check for git repo and discover remote.
    2. Authenticate with GitHub using the device flow.
    3. Verify repository access.
    4. Create or retrieve the repo-specific encryption key from GitHub Gist.
    """
    console.print("[bold blue]Initializing envsync...[/bold blue]")

    if not git_utils.is_git_repo():
        console.print("[red]Error: Not a git repository.[/red]")
        raise typer.Exit(code=1)

    repo_root = git_utils.get_repo_root()
    if not repo_root:
        console.print("[red]Error: Could not determine repository root.[/red]")
        raise typer.Exit(code=1)

    repo_url = git_utils.get_remote_url()
    if not repo_url:
        console.print("[red]Error: Could not find 'origin' remote URL.[/red]")
        raise typer.Exit(code=1)

    console.print(f"Detected repo: [green]{repo_url}[/green]")

    # Authenticate with GitHub via device flow.
    try:
        token = github.device_flow_login()
    except Exception as exc:
        console.print(f"[red]GitHub authentication failed: {exc}[/red]")
        raise typer.Exit(code=1)

    if not github.check_repo_access(token, repo_url):
        console.print(
            "[red]Error: GitHub token does not have write access to this repository.[/red]"
        )
        raise typer.Exit(code=1)

    repo_id = _get_repo_id(repo_url)
    config_path = repo_root / ".envsync"

    # Check if .envsync config already exists
    if config_path.exists():
        console.print("[yellow].envsync already configured for this repo.[/yellow]")
        try:
            with config_path.open("r") as f:
                config = json.load(f)

            # Fetch existing key from Gist
            key = github.get_key_from_gist(token, config["gist_id"])
            # Store in local keychain for this machine
            keychain.store_key(repo_id, key)
            console.print(
                "[green]✔ Key retrieved from GitHub Gist and stored locally![/green]"
            )
        except Exception as exc:
            console.print(f"[red]Failed to retrieve key from Gist: {exc}[/red]")
            raise typer.Exit(code=1)
    else:
        # Generate new key and create Gist
        try:
            key = encrypt.generate_key()
            gist_id = github.create_private_gist(token, repo_id, key)

            # Store key locally
            keychain.store_key(repo_id, key)

            # Save config file
            config = {"gist_id": gist_id, "repo_url": repo_url}
            with config_path.open("w") as f:
                json.dump(config, f, indent=2)

            console.print(
                "[green]✔ Key generated and stored in private GitHub Gist![/green]"
            )
            console.print(
                "[yellow]⚠ Important: Commit .envsync to your repo:[/yellow]"
            )
            console.print("  [cyan]git add .envsync[/cyan]")
            console.print("  [cyan]git commit -m 'Add envsync config'[/cyan]")
            console.print("  [cyan]git push[/cyan]")
        except Exception as exc:
            console.print(f"[red]Failed to create Gist: {exc}[/red]")
            raise typer.Exit(code=1)

    console.print("[bold green]✔ Envsync initialized successfully![/bold green]")
    console.print("You can now run [bold]envsync seal[/bold] to encrypt your .env file.")


@app.command()
def open() -> None:
    """
    Decrypt the ``.env.enc`` file in the current repo into ``.env``.
    """
    console.print("[bold blue]Opening environment...[/bold blue]")

    if not git_utils.is_git_repo():
        console.print("[red]Error: Not a git repository.[/red]")
        raise typer.Exit(code=1)

    repo_root = git_utils.get_repo_root()
    if not repo_root:
        console.print("[red]Error: Could not determine repository root.[/red]")
        raise typer.Exit(code=1)

    repo_url = git_utils.get_remote_url()
    if not repo_url:
        console.print("[red]Error: Could not find 'origin' remote URL.[/red]")
        raise typer.Exit(code=1)

    repo_id = _get_repo_id(repo_url)

    # Check local keychain first
    key = keychain.retrieve_key(repo_id)

    if not key:
        # Not in keychain - fetch from Gist
        console.print(
            "[yellow]Key not found locally. Fetching from GitHub Gist...[/yellow]"
        )

        config_path = repo_root / ".envsync"
        if not config_path.exists():
            console.print(
                "[red].envsync config not found.[/red] "
                "Run [bold]envsync init[/bold] first."
            )
            raise typer.Exit(code=1)

        try:
            with config_path.open("r") as f:
                config = json.load(f)
        except Exception as exc:
            console.print(f"[red]Failed to read .envsync config: {exc}[/red]")
            raise typer.Exit(code=1)

        # Authenticate and fetch key
        try:
            token = github.device_flow_login()
            key = github.get_key_from_gist(token, config["gist_id"])

            # Store locally for next time
            keychain.store_key(repo_id, key)
            console.print("[green]✔ Key retrieved from GitHub Gist![/green]")
        except Exception as exc:
            console.print(f"[red]Failed to fetch key from Gist: {exc}[/red]")
            raise typer.Exit(code=1)

    try:
        path = encrypt.decrypt_env(repo_root, key)
    except FileNotFoundError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)
    except Exception as exc:
        console.print(f"[red]Failed to decrypt environment: {exc}[/red]")
        raise typer.Exit(code=1)

    console.print(
        f"[bold green]✔ .env file decrypted and ready at [cyan]{path}[/cyan]![/bold green]"
    )


@app.command()
def seal() -> None:
    """
    Encrypt the ``.env`` file in the current repo into ``.env.enc``.
    """
    console.print("[bold blue]Sealing environment...[/bold blue]")

    if not git_utils.is_git_repo():
        console.print("[red]Error: Not a git repository.[/red]")
        raise typer.Exit(code=1)

    repo_root = git_utils.get_repo_root()
    if not repo_root:
        console.print("[red]Error: Could not determine repository root.[/red]")
        raise typer.Exit(code=1)

    repo_url = git_utils.get_remote_url()
    if not repo_url:
        console.print("[red]Error: Could not find 'origin' remote URL.[/red]")
        raise typer.Exit(code=1)

    repo_id = _get_repo_id(repo_url)
    key = keychain.retrieve_key(repo_id)
    if not key:
        console.print(
            "[red]No encryption key found for this repo.[/red] "
            "Run [bold]envsync init[/bold] first."
        )
        raise typer.Exit(code=1)

    try:
        path = encrypt.encrypt_env(repo_root, key)
    except FileNotFoundError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)
    except Exception as exc:  # pragma: no cover - defensive
        console.print(f"[red]Failed to encrypt environment: {exc}[/red]")
        raise typer.Exit(code=1)

    console.print(
        f"[bold green]✔ .env encrypted to [cyan]{path}[/cyan]![/bold green]"
    )
    console.print("You can now `git add .env.enc` and commit.")


@app.command()
def status() -> None:
    """
    Show the status of the current repository and envsync files.
    """
    table = Table(title="Envsync Status")
    table.add_column("Item", style="cyan")
    table.add_column("Status", style="magenta")

    in_repo = git_utils.is_git_repo()
    if not in_repo:
        table.add_row("Git Repo", "[red]✘ Not a git repository[/red]")
        console.print(table)
        return

    repo_root = git_utils.get_repo_root() or Path.cwd()
    table.add_row("Git Repo", f"✔ Detected at {repo_root}")

    repo_url = git_utils.get_remote_url()
    if repo_url:
        table.add_row("Remote (origin)", repo_url)
        repo_id = _get_repo_id(repo_url)
        key = keychain.retrieve_key(repo_id)
        if key:
            table.add_row("Key", "[green]✔ Found in keychain[/green]")
        else:
            table.add_row("Key", "[red]✘ Missing (run envsync init)[/red]")
    else:
        table.add_row("Remote (origin)", "[red]✘ Not configured[/red]")
        table.add_row("Key", "[red]✘ Unknown (no remote)[/red]")

    env_path = repo_root / ".env"
    env_enc_path = repo_root / ".env.enc"
    table.add_row(".env", "[green]✔ Present[/green]" if env_path.exists() else "[red]✘ Missing[/red]")
    table.add_row(
        ".env.enc",
        "[green]✔ Present[/green]" if env_enc_path.exists() else "[red]✘ Missing[/red]",
    )

    console.print(table)


if __name__ == "__main__":  # pragma: no cover - manual invocation
    app()
