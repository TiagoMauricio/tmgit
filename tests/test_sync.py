import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import call, patch

from tmgit.apps import sync_app
from tmgit.helpers import git_operations as git


class SyncTests(unittest.TestCase):
    def test_current_pulls_the_checked_out_branch_from_origin(self):
        with tempfile.TemporaryDirectory() as repo:
            subprocess.run(["git", "init", "-q", "-b", "feature/example", repo], check=True)
            with patch.object(git, "_execute") as execute:
                execute.return_value.returncode = 0
                git.sync_repo(repo, current=True)

            self.assertEqual(
                execute.call_args_list,
                [
                    call(["git", "fetch", "origin"], work_dir=repo),
                    call(
                        ["git", "pull", "origin", "feature/example"], work_dir=repo
                    ),
                ],
            )

    def test_sync_repo_fetches_before_checking_out_and_pulling_main(self):
        with tempfile.TemporaryDirectory() as repo:
            Path(repo, ".git").mkdir()
            with patch.object(git, "_find_main", return_value="main"), patch.object(
                git, "_execute"
            ) as execute:
                execute.return_value.returncode = 0
                git.sync_repo(repo)

            self.assertEqual(
                [call.args[0] for call in execute.call_args_list],
                [
                    ["git", "fetch", "origin"],
                    ["git", "checkout", "main"],
                    ["git", "pull", "origin", "main"],
                ],
            )

    def test_fetch_failure_skips_the_repository(self):
        with tempfile.TemporaryDirectory() as repo:
            Path(repo, ".git").mkdir()
            with patch.object(
                git, "_execute", side_effect=git.ExecutionError
            ) as execute:
                git.sync_repo(repo)

            self.assertEqual(
                [call.args[0] for call in execute.call_args_list],
                [["git", "fetch", "origin"]],
            )

    def test_detached_head_does_not_pull_the_remote_default(self):
        with tempfile.TemporaryDirectory() as repo:
            Path(repo, ".git").mkdir()
            with patch.object(git, "_find_current", return_value=""), patch.object(
                git, "_execute"
            ) as execute:
                git.sync_repo(repo, current=True)

            execute.assert_not_called()

    def test_sync_repo_uses_full_remote_default_branch_name(self):
        for branch in ("trunk", "release/stable", "teams/platform/stable"):
            with self.subTest(branch=branch), tempfile.TemporaryDirectory() as root:
                root = Path(root)
                origin = root / "origin"
                local = root / "local"
                subprocess.run(["git", "init", "-q", "-b", branch, origin], check=True)

                def run_git(*args, cwd):
                    return subprocess.run(
                        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
                    ).stdout.strip()

                run_git("config", "user.name", "Sync Test", cwd=origin)
                run_git("config", "user.email", "sync@example.invalid", cwd=origin)
                (origin / "data.txt").write_text("initial\n")
                run_git("add", "data.txt", cwd=origin)
                run_git("commit", "-m", "initial", cwd=origin)
                run_git("clone", str(origin), str(local), cwd=root)
                run_git("switch", "-c", "feature", cwd=local)
                (origin / "data.txt").write_text("updated\n")
                run_git("commit", "-am", "update", cwd=origin)

                result = subprocess.run(
                    [sys.executable, "-m", "tmgit.main", "sync", "repo"],
                    cwd=local,
                    env={
                        **os.environ,
                        "HOME": str(root / "home"),
                        "XDG_CONFIG_HOME": str(root / "config"),
                        "APPDATA": str(root / "appdata"),
                    },
                    capture_output=True,
                    text=True,
                )

                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(run_git("branch", "--show-current", cwd=local), branch)
                self.assertEqual((local / "data.txt").read_text(), "updated\n")


class WorkspaceProgressTests(unittest.TestCase):
    def test_tracks_every_directory_including_skipped_ones(self):
        with tempfile.TemporaryDirectory() as root, redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()):
            for name in ("first", "two words", "last"):
                (Path(root) / name).mkdir()

            attempts = []

            def attempt(path):
                attempts.append(Path(path).name)
                if len(attempts) == 1:
                    raise sync_app.IsNotGitRepository()
                if len(attempts) == 2:
                    raise sync_app.IsNotDirectory()

            with patch.object(sync_app, "load_config", return_value={"demo": root}), \
                    patch.object(sync_app, "sync_repo", side_effect=attempt):
                sync_app.ws("demo")
            self.assertEqual(output.getvalue().count("Checking 3 directories"), 1)
            self.assertIn("100%", output.getvalue())
            self.assertCountEqual(attempts, ["first", "two words", "last"])
            self.assertIn("not a git repository", " ".join(output.getvalue().split()))
            self.assertIn("not a directory", " ".join(output.getvalue().split()))

    def test_empty_workspace(self):
        with tempfile.TemporaryDirectory() as root, redirect_stderr(io.StringIO()) as output:
            with patch.object(sync_app, "load_config", return_value={"demo": root}), \
                    patch.object(sync_app, "sync_repo") as sync:
                sync_app.ws("demo")
            sync.assert_not_called()
            self.assertIn("No directories to sync.", output.getvalue())
