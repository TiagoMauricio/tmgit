import typer
from platformdirs import PlatformDirs
from rich import print
from rich.console import Console
from rich.table import Table
from pathlib import Path

DEFAULT_GIT_DIR = Path.home() / "git"
CONFIG_FILE_NAME = "config.json"
CONFIG_DIR = Path(PlatformDirs("tmgit").user_config_dir)
CONFIG_FILE = CONFIG_DIR / CONFIG_FILE_NAME
CONFIG_DIR.mkdir(parents=True, exist_ok=True)

err_console = Console(stderr=True)
app = typer.Typer(no_args_is_help=True)

def ensure_workspace_dir(path: Path):
    if not Path(path).is_dir():
        print(f"[red]ERROR:[/red] Workspace directory '{path}' is not a directory.")
        exit(1)
    if not Path(path).exists():
        print(f"[yellow]WARNING:[/yellow] The provided path does not exist. Do you want to create the directory workspace?")
        if not typer.confirm("Create it now?"):
            print("INFO: Creation cancelled, no changes made.")
            exit(0)
        else:
            path.mkdir(parents=True, exist_ok=True)
            print(f"[green]SUCCESS:[/green] Created '{path}'.")
