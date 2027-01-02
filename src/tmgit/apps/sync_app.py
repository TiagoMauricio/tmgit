import subprocess
import sys

from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path
from typer import Typer, progressbar
from rich import print

from tmgit.apps.config import load_config
from tmgit.helpers.constants import HELP_SYNC_CURRENT, HELP_SYNC_REPO, HELP_SYNC_WS
from tmgit.helpers.exceptions import IsNotDirectory, IsNotGitRepository
from tmgit.helpers.git_operations import err_console, sync_repo

app: Typer = Typer(no_args_is_help=True)


class _WorkspaceProgress:
    """Keep Typer's latest frame separate from ordinary output."""

    def __init__(self, stream):
        self.stream = stream
        self.frame = ""

    def __getattr__(self, name):
        return getattr(self.stream, name)

    def write(self, text):
        if "\n" in text:
            self.frame = ""
        elif "\r" in text:
            self.frame = text
        return self.stream.write(text)

    def write_logs(self, messages):
        if self.frame:
            self.stream.write("\r\033[2K")
            self.stream.flush()
        for stream, text in messages:
            stream.write(text)
            stream.flush()
        if self.frame:
            self.stream.write(self.frame)
            self.stream.flush()


@contextmanager
def _workspace_logs(progress):
    if not progress.isatty():
        yield
        return

    # Keep complete log lines out of the progress frame. Restore the same
    # frame immediately after each line, even while the current repo runs.
    messages = []

    class LogStream:
        def __init__(self, stream):
            self.stream = stream

        def __getattr__(self, name):
            return getattr(self.stream, name)

        def write(self, text):
            if not self.stream.isatty():
                return self.stream.write(text)
            end = text.rfind("\n") + 1
            if end:
                messages.append((self.stream, text[:end]))
                progress.write_logs(messages)
                messages.clear()
            if text[end:]:
                messages.append((self.stream, text[end:]))
            return len(text)

        def flush(self):
            self.stream.flush()

    try:
        with redirect_stdout(LogStream(sys.stdout)), redirect_stderr(LogStream(sys.stderr)):
            yield
    finally:
        if messages:
            # A partial terminal log must finish its line before restoring
            # the progress frame. Redirected output is passed through as-is.
            messages.append((messages[-1][0], "\n"))
            progress.write_logs(messages)


# TODO:
# - move git operations to its own app, extract generic functions, keep private ones
@app.command(help=HELP_SYNC_WS)
def ws(name: str):
    config = load_config()
    if name in config:
        ws_location = config[name]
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
        progress = _WorkspaceProgress(sys.stderr)
        with progressbar(
            repo_list,
            label=f"Checking {count} {noun}",
            show_pos=True,
            width=0,
            item_show_func=lambda path: Path(path).name if path is not None else None,
            file=progress,
        ) as directories:
            for repo_path in directories:
                with _workspace_logs(progress):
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
