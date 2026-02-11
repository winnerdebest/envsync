from typer.testing import CliRunner
from envsync.cli import app

runner = CliRunner()

def test_app():
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "envsync: Sync encrypted .env files with GitHub" in result.stdout

def test_status():
    result = runner.invoke(app, ["status"])
    assert result.exit_code == 0
    assert "Envsync Status" in result.stdout

# Suggested test commands:
# pytest tests/
# envsync --help
# envsync status
