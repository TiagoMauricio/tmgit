import io
import re
import sys
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from rich.console import Console

from tmgit.apps import sync_app
from tmgit.helpers import git_operations as git


class SyncTests(unittest.TestCase):
    def test_current_pulls_the_checked_out_branch_from_origin(self):
        with tempfile.TemporaryDirectory() as repo:
            subprocess.run(["git", "init", "-q", "-b", "feature/example", repo], check=True)
            with patch.object(git, "_execute") as execute:
                execute.return_value.returncode = 0
                git.sync_repo(repo, current=True)

            execute.assert_called_once_with(
                ["git", "pull", "origin", "feature/example"], work_dir=repo
            )

    def test_detached_head_does_not_pull_the_remote_default(self):
        with tempfile.TemporaryDirectory() as repo:
            Path(repo, ".git").mkdir()
            with patch.object(git, "_find_current", return_value=""), patch.object(
                git, "_execute"
            ) as execute:
                git.sync_repo(repo, current=True)

            execute.assert_not_called()


class TerminalOutput(io.StringIO):
    def isatty(self):
        return True

    def rows(self):
        # Rich redraws the live line with carriage return and ANSI erase-line.
        return [
            re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", line.rsplit("\r", 1)[-1])
            for line in self.getvalue().split("\n")
        ]


class WorkspaceProgressTests(unittest.TestCase):
    def test_progress_precedes_each_attempt_including_skips(self):
        output = TerminalOutput()
        console = Console(file=output, force_terminal=True, width=200, color_system=None)
        with tempfile.TemporaryDirectory() as root, redirect_stderr(output), redirect_stdout(output):
            for name in ("first", "two words", "[last]"):
                (Path(root) / name).mkdir()
            attempts = []

            def attempt(path, *, log):
                name = Path(path).name
                attempts.append(name)
                self.assertIn(f"{len(attempts) - 1}/3", output.rows()[-1])
                self.assertIn(f"Checking 3 directories: {name}", output.rows()[-1])
                log(f"Trying: {name}", markup=False)
                console.print(f"Error detail: {name}", markup=False)
                self.assertIn(f"Trying: {name}", output.rows())
                self.assertIn(f"Error detail: {name}", output.rows())
                self.assertIn(f"Checking 3 directories: {name}", output.rows()[-1])
                if len(attempts) == 1:
                    raise sync_app.IsNotGitRepository()
                if len(attempts) == 2:
                    raise sync_app.IsNotDirectory()

            with patch.dict("os.environ", {"TERM": "xterm-256color"}), \
                    patch.object(sync_app, "err_console", console), \
                    patch.object(sync_app, "load_config", return_value={"demo": root}), \
                    patch.object(sync_app, "sync_repo", side_effect=attempt):
                sync_app.ws("demo")
            self.assertCountEqual(attempts, ["first", "two words", "[last]"])
            self.assertEqual(sum("Checking 3 directories" in row for row in output.rows()), 1)
            self.assertIn("3/3", output.rows()[-2])
            self.assertIn("not a git repository", " ".join(output.getvalue().split()))
            self.assertIn("not a directory", " ".join(output.getvalue().split()))

    def test_redirected_progress_preserves_stdout_and_counts_skips(self):
        with tempfile.TemporaryDirectory() as root, redirect_stderr(io.StringIO()) as error, redirect_stdout(io.StringIO()) as output:
            console = Console(file=error, force_terminal=False, width=200)
            for name in ("first", "two words", "last"):
                (Path(root) / name).mkdir()
            attempts = []

            def attempt(path, *, log):
                attempts.append(Path(path).name)
                log(f"Trying: {attempts[-1]}")
                if len(attempts) == 1:
                    raise sync_app.IsNotGitRepository()
                if len(attempts) == 2:
                    raise sync_app.IsNotDirectory()

            with patch.object(sync_app, "err_console", console), \
                    patch.object(sync_app, "load_config", return_value={"demo": root}), \
                    patch.object(sync_app, "sync_repo", side_effect=attempt):
                sync_app.ws("demo")
            self.assertCountEqual(attempts, ["first", "two words", "last"])
            self.assertEqual(error.getvalue(), "Checking 3 directories\n")
            self.assertNotIn("Checking", output.getvalue())
            self.assertIn("not a git repository", " ".join(output.getvalue().split()))
            self.assertIn("not a directory", " ".join(output.getvalue().split()))
            for name in attempts:
                self.assertIn(f"Trying: {name}", output.getvalue())

    def test_terminal_logs_preserve_stream_order(self):
        terminal = TerminalOutput()
        console = Console(file=terminal, force_terminal=True, width=200, color_system=None)
        with tempfile.TemporaryDirectory() as root, redirect_stdout(terminal), redirect_stderr(terminal):
            (Path(root) / "repo").mkdir()

            def attempt(path, *, log):
                self.assertTrue(sys.stdout.isatty())
                console.print("git error")
                log("skipping")

            with patch.dict("os.environ", {"TERM": "xterm-256color"}), \
                    patch.object(sync_app, "err_console", console), \
                    patch.object(sync_app, "load_config", return_value={"demo": root}), \
                    patch.object(sync_app, "sync_repo", side_effect=attempt):
                sync_app.ws("demo")
            self.assertLess(terminal.rows().index("git error"), terminal.rows().index("skipping"))
            self.assertEqual(sum("Checking 1 directory" in row for row in terminal.rows()), 1)

    def test_redirected_stdout_does_not_disturb_terminal_progress(self):
        terminal = TerminalOutput()
        output = io.StringIO()
        console = Console(file=terminal, force_terminal=True, width=200, color_system=None)
        with tempfile.TemporaryDirectory() as root, redirect_stdout(output), redirect_stderr(terminal):
            (Path(root) / "repo").mkdir()

            def attempt(path, *, log):
                frame = terminal.getvalue()
                log("status")
                self.assertEqual(output.getvalue(), "status\n")
                self.assertEqual(terminal.getvalue(), frame)
                console.print("error")
                self.assertIn("error", terminal.rows())
                self.assertIn("Checking 1 directory: repo", terminal.rows()[-1])

            with patch.dict("os.environ", {"TERM": "xterm-256color"}), \
                    patch.object(sync_app, "err_console", console), \
                    patch.object(sync_app, "load_config", return_value={"demo": root}), \
                    patch.object(sync_app, "sync_repo", side_effect=attempt):
                sync_app.ws("demo")
            self.assertEqual(sum("Checking 1 directory" in row for row in terminal.rows()), 1)

    def test_empty_workspace(self):
        with tempfile.TemporaryDirectory() as root, redirect_stderr(io.StringIO()) as output:
            with patch.object(sync_app, "load_config", return_value={"demo": root}), \
                    patch.object(sync_app, "sync_repo") as sync:
                sync_app.ws("demo")
            sync.assert_not_called()
            self.assertIn("No directories to sync.", output.getvalue())
            self.assertNotIn("Checking", output.getvalue())
