import typer
from rich import print
from pathlib import Path

app = typer.Typer(no_args_is_help=True)

def ensure_workspace_dir(path: Path):
    if not Path(path).exists():
        print(f"[yellow]WARNING:[/yellow] The provided path does not exist. Do you want to create the directory workspace?")
        if not typer.confirm("Create it now?"):
            print("INFO: Creation cancelled, no changes made.")
            exit(0)
        else:
            path.mkdir(parents=True, exist_ok=True)
            print(f"[green]SUCCESS:[/green] Created '{path}'.")
    if not Path(path).is_dir():
        print(f"[red]ERROR:[/red] '{path}' is not a directory.")
        exit(1)
