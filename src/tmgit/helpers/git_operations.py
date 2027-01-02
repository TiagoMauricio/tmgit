import subprocess
import sys
from pathlib import Path

from rich import print
from rich.console import Console
from typer import secho

from tmgit.helpers.exceptions import ExecutionError, IsNotDirectory, IsNotGitRepository

err_console = Console(stderr=True)


# I know functions are usually supposed to do only one thing
# however it seems a bit overkill to implement a function just
# to handle output
def _execute(command_list: list, work_dir: str | None = str(Path.cwd())):
    # print(f"[green]Executing:[/green] {command_list}")
    result = subprocess.run(command_list, cwd=work_dir, capture_output=True, text=True)
    if result.returncode == 0:
        # print(result.stdout)
        return result
    else:
        if result.stderr:
            secho(
                result.stderr, err=True, fg="red", nl=not result.stderr.endswith("\n"),
                file=sys.stderr if sys.stderr.isatty() else err_console.file,
            )
        raise ExecutionError


def _check_if_git(path: str):
    cwd_git_file = Path(f"{path}/.git")
    if not cwd_git_file.exists():
        raise IsNotGitRepository


def _find_current(repo_dir: str | None = None):
    result = subprocess.run(
        "git branch --show-current".split(),
        capture_output=True,
        text=True,
        cwd=repo_dir,
    )
    if result.returncode == 0:
        return result.stdout.rstrip()
    else:
        err_console.print(
            f"[red]Failed to fetch current branch with err: {result.stderr}[/red]"
        )
        exit(1)


def _find_main(repo_dir: str | None = None):
    result = _execute(
        ["git", "symbolic-ref", "refs/remotes/origin/HEAD"],
        work_dir=repo_dir,
    )
    return result.stdout.strip().removeprefix("refs/remotes/origin/")


def _commit_current(message: str):
    return _execute(["git", "commit", "-am", message])


def _fetch(repo_path: str):
    return _execute(["git", "fetch", "origin"], work_dir=repo_path)


def _pull_current(repo_path: str):
    current_branch = _find_current(repo_path)
    if not current_branch:
        err_console.print("[yellow]Cannot sync the current branch with a detached HEAD.[/yellow]")
        raise ExecutionError
    _fetch(repo_path)
    return _execute(["git", "pull", "origin", current_branch], work_dir=repo_path)


def sync_current():
    repo_path = str(Path.cwd())
    _check_if_git(repo_path)
    return _pull_current(repo_path)


def sync_repo(repo_path: str, current: bool = False):
    if not Path(repo_path).is_dir():
        raise IsNotDirectory(f"Provided path {repo_path} is not a directory.")
    _check_if_git(repo_path)
    print(f"INFO: Synching repo: {repo_path}")
    # TODO: fetch output and send to file log
    try:
        if not current:
            _fetch(repo_path)
            main_branch = _find_main(repo_path)
            checkout = _execute(["git", "checkout", main_branch], work_dir=repo_path)
            print("[green]SUCCESS:[/green] checkout to main") if checkout.returncode == 0 else print(
                "[red]ERROR:[/red] failed checkout", checkout.stderr
            )
            result = _execute(["git", "pull", "origin", main_branch], work_dir=repo_path)
        else:
            result = _pull_current(repo_path)
        if result.returncode != 0:
            raise ExecutionError(result.stderr)
        else:
            print("[green]SUCCESS:[/green] Repo was synched")

    except ExecutionError:
        print(f"[yellow]WARNING:[/yellow] Skipping: {repo_path}")


def send(message):
    _check_if_git(str(Path.cwd()))
    if message:
        # Match commit -a: staged additions count, untracked files do not.
        status = _execute(["git", "status", "--porcelain", "--untracked-files=no"])
        if not status.stdout.strip():
            print("[yellow]Nothing to commit.[/yellow] Run tmgit send to push existing commits.")
            return
        _commit_current(message)
    return _execute(["git", "push", "origin", "HEAD"])
