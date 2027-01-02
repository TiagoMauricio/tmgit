import subprocess

from pathlib import Path
from typer import Typer
from rich import print
from rich.progress import track

from tmgit.apps.config import load_config
from tmgit.helpers.constants import HELP_SYNC_CURRENT, HELP_SYNC_REPO, HELP_SYNC_WS
from tmgit.helpers.exceptions import IsNotDirectory, IsNotGitRepository
from tmgit.helpers.git_operations import err_console, sync_repo

app: Typer = Typer(no_args_is_help=True)


# TODO:
# - move git operations to its own app, extract generic functions, keep private ones
@app.command(help=HELP_SYNC_WS)
def ws(name: str):
    config = load_config()
    if name in config:
        ws_location = config[name]
        if not Path(ws_location).is_absolute():
            # Verify and reject relative directories.
            print(f"[red]ERROR:[/red] {ws_location} is not an absolute path. Please provide an absolute path to configure the workspace.")
            exit(1)
        repo_list = subprocess.run(
            ["find", ws_location, "-maxdepth", "1", "-type", "d"],
            capture_output=True,
            text=True,
        ).stdout.split("\n")
        # Remove the directory itself and usual empty string at the end
        repo_list.remove(ws_location)
        repo_list.remove("")
        if not repo_list:
            err_console.print("No directories to sync.")
            return
        count = len(repo_list)
        noun = "directory" if count == 1 else "directories"
        for repo_path in track(repo_list, description=f"Checking {count} {noun}"):
            try:
                sync_repo(repo_path)
            except IsNotDirectory:
                print(
                    f"[yellow]WARNING[/yellow]: path {repo_path} is not a directory."
                )
                print(f"INFO: Ignoring {repo_path}")
            except IsNotGitRepository:
                print(
                    f"[yellow]WARNING[/yellow]: path {repo_path} is not a git repository."
                )
                print(f"INFO: Ignoring {repo_path}")
        return
    err_console.print("ERROR: name doesn't exist")
    exit(1)


@app.command(help=HELP_SYNC_CURRENT)
def current():
    try:
        sync_repo(repo_path = str(Path.cwd()), current=True)
    except IsNotGitRepository:
        print(f"[red]ERROR:[/red] This directory is not a repository.")
        exit(1)

@app.command(help=HELP_SYNC_REPO)
def repo():
    try:
        sync_repo(str(Path.cwd()))
    except IsNotGitRepository:
        print(f"[red]ERROR:[/red] This directory is not a repository.")
        exit(1)
