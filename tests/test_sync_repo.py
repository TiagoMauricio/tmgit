"""Regression tests for sync_repo (issue #4)."""

import subprocess
import unittest
from unittest.mock import patch

from tmgit.helpers import git_operations


def _ok(*args, **kwargs):
    return subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")


class SyncRepoTest(unittest.TestCase):
    def test_skips_checkout_when_already_on_main(self):
        calls = []

        def execute(command_list, work_dir=None):
            calls.append(list(command_list))
            return _ok()

        with (
            patch.object(git_operations, "_execute", side_effect=execute),
            patch.object(git_operations, "_check_if_git"),
            patch.object(git_operations, "_find_main", return_value="main"),
            patch.object(git_operations, "_find_current", return_value="main"),
            patch.object(git_operations.Path, "is_dir", return_value=True),
        ):
            git_operations.sync_repo("/home/user/proj")

        self.assertEqual(calls, [["git", "pull", "origin", "main"]])

    def test_checks_out_main_when_on_another_branch(self):
        calls = []

        def execute(command_list, work_dir=None):
            calls.append(list(command_list))
            return _ok()

        with (
            patch.object(git_operations, "_execute", side_effect=execute),
            patch.object(git_operations, "_check_if_git"),
            patch.object(git_operations, "_find_main", return_value="main"),
            patch.object(git_operations, "_find_current", return_value="feature"),
            patch.object(git_operations.Path, "is_dir", return_value=True),
        ):
            git_operations.sync_repo("/home/user/proj")

        self.assertEqual(
            calls,
            [["git", "checkout", "main"], ["git", "pull", "origin", "main"]],
        )


if __name__ == "__main__":
    unittest.main()
