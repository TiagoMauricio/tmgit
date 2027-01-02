import io
import sys
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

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


class WorkspaceProgressTests(unittest.TestCase):
    def test_progress_precedes_each_attempt_including_skips(self):
        output = TerminalOutput()
        with tempfile.TemporaryDirectory() as root, redirect_stderr(output), redirect_stdout(output):
            for name in ("first", "two words", "last"):
                (Path(root) / name).mkdir()
            attempts = []

            def attempt(path):
                name = Path(path).name
                attempts.append(name)
                self.assertIn(f"{len(attempts) - 1}/3", output.getvalue())
                self.assertTrue(output.getvalue().rstrip().split("\n")[-1].endswith(name))
                self.assertFalse(output.getvalue().endswith("\n"))
                print(f"Trying: {name}")
                # Status is visible immediately (not buffered until the repo
                # finishes), and the current progress frame is still live.
                self.assertIn(f"Trying: {name}\n", output.getvalue())
                self.assertTrue(output.getvalue().rstrip().split("\n")[-1].endswith(name))
                print(f"Error detail: {name}", file=sys.stderr)
                self.assertIn(f"Error detail: {name}\n", output.getvalue())
                self.assertTrue(output.getvalue().rstrip().split("\n")[-1].endswith(name))
                if len(attempts) == 1:
                    raise sync_app.IsNotGitRepository()
                if len(attempts) == 2:
                    raise sync_app.IsNotDirectory()

            with patch.object(sync_app, "load_config", return_value={"demo": root}), \
                    patch.object(sync_app, "sync_repo", side_effect=attempt):
                sync_app.ws("demo")
            self.assertCountEqual(attempts, ["first", "two words", "last"])
            # Treat carriage returns as rewrites of the current terminal row.
            rows = [line.split("\r")[-1].removeprefix("\033[2K") for line in output.getvalue().split("\n")]
            self.assertEqual(sum("Checking 3 directories" in row for row in rows), 1)
            for name in attempts:
                self.assertIn(f"Trying: {name}", rows)
            self.assertIn("3/3", output.getvalue())
            self.assertNotIn("Checking directory", output.getvalue())
            self.assertIn("not a git repository", " ".join(output.getvalue().split()))
            self.assertIn("not a directory", " ".join(output.getvalue().split()))

    def test_redirected_progress_preserves_stdout_and_counts_skips(self):
        with tempfile.TemporaryDirectory() as root, redirect_stderr(io.StringIO()) as error, redirect_stdout(io.StringIO()) as output:
            for name in ("first", "two words", "last"):
                (Path(root) / name).mkdir()
            attempts = []

            def attempt(path):
                attempts.append(Path(path).name)
                print(f"Trying: {attempts[-1]}")
                if len(attempts) == 1:
                    raise sync_app.IsNotGitRepository()
                if len(attempts) == 2:
                    raise sync_app.IsNotDirectory()

            with patch.object(sync_app, "load_config", return_value={"demo": root}), \
                    patch.object(sync_app, "sync_repo", side_effect=attempt):
                sync_app.ws("demo")
            self.assertCountEqual(attempts, ["first", "two words", "last"])
            self.assertIn("Checking 3 directories", error.getvalue())
            self.assertEqual(error.getvalue().count("Checking 3 directories"), 1)
            self.assertNotIn("\r", error.getvalue())
            self.assertNotIn("Checking", output.getvalue())
            self.assertIn("not a git repository", " ".join(output.getvalue().split()))
            self.assertIn("not a directory", " ".join(output.getvalue().split()))
            for name in attempts:
                self.assertIn(f"Trying: {name}", output.getvalue())

    def test_terminal_logs_preserve_stream_order(self):
        terminal = TerminalOutput()
        with redirect_stdout(terminal), redirect_stderr(terminal):
            progress = sync_app._WorkspaceProgress(terminal)
            with sync_app._workspace_logs(progress):
                self.assertTrue(sys.stdout.isatty())
                print("git error", file=sys.stderr)
                print("skipping")
        self.assertTrue(terminal.getvalue().endswith("git error\nskipping\n"))

    def test_redirected_stdout_does_not_disturb_terminal_progress(self):
        terminal = TerminalOutput()
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(terminal):
            progress = sync_app._WorkspaceProgress(terminal)
            progress.write("\rChecking 1 directory 0/1 repo")
            frame = terminal.getvalue()
            with sync_app._workspace_logs(progress):
                print("status")
                self.assertEqual(output.getvalue(), "status\n")
                self.assertEqual(terminal.getvalue(), frame)
                print("error", file=sys.stderr)
                self.assertTrue(terminal.getvalue().endswith(frame))
                self.assertIn("error\n", terminal.getvalue())

    def test_empty_workspace(self):
        with tempfile.TemporaryDirectory() as root, redirect_stderr(io.StringIO()) as output:
            with patch.object(sync_app, "load_config", return_value={"demo": root}), \
                    patch.object(sync_app, "sync_repo") as sync:
                sync_app.ws("demo")
            sync.assert_not_called()
            self.assertIn("No directories to sync.", output.getvalue())
            self.assertNotIn("Checking", output.getvalue())
