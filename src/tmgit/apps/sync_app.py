import subprocess
import sys

from pathlib import Path
from typer import Typer
from rich import print
from rich.progress import BarColumn, MofNCompleteColumn, Progress, TextColumn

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
        label = f"Checking {count} {noun}"
        terminal = err_console.is_terminal and not err_console.is_dumb_terminal
        if not terminal:
            err_console.print(label)
        # Use Rich's tracker and its own console for terminal log lines. Keep
        # redirected stdout separate so status can still be logged to a file.
        log = err_console.print if terminal and sys.stdout.isatty() else print
        with Progress(
            TextColumn("{task.description}", markup=False),
            BarColumn(),
            MofNCompleteColumn(),
            console=err_console,
            auto_refresh=False,
            redirect_stdout=sys.stdout.isatty(),
            disable=not terminal,
        ) as progress:
            task = progress.add_task(label, total=count)
            for repo_path in progress.track(repo_list, task_id=task):
                progress.update(task, description=f"{label}: {Path(repo_path).name}", refresh=True)
                try:
                    sync_repo(repo_path, log=log)
                except IsNotDirectory:
                    log(f"[yellow]WARNING[/yellow]: path {repo_path} is not a directory.")
                    log(f"INFO: Ignoring {repo_path}")
                except IsNotGitRepository:
                    log(f"[yellow]WARNING[/yellow]: path {repo_path} is not a git repository.")
                    log(f"INFO: Ignoring {repo_path}")
            progress.update(task, description=label, refresh=True)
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
