import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import call, patch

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


class SyncWsTests(unittest.TestCase):
    def test_ws_with_missing_directory_exits_with_error(self):
        from typer.testing import CliRunner

        from tmgit.apps import sync_app

        missing = str(Path(tempfile.gettempdir(), "tmgit-does-not-exist").resolve())
        with patch.object(sync_app, "load_config", return_value={"test": missing}):
            result = CliRunner().invoke(sync_app.app, ["ws", "test"])

        self.assertEqual(result.exit_code, 1)
        self.assertNotIsInstance(result.exception, ValueError)
