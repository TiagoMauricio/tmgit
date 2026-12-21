import io
import subprocess
import tempfile
import unittest
from contextlib import chdir, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from tmgit.helpers import git_operations as git


class SendTests(unittest.TestCase):
    def test_no_tracked_changes_skips_both_commit_and_push(self):
        with tempfile.TemporaryDirectory() as directory, chdir(directory):
            subprocess.run(["git", "init", "-q"], check=True)
            for untracked in (False, True):
                if untracked:
                    Path("new.txt").write_text("not staged")
                with self.subTest(untracked=untracked), redirect_stdout(io.StringIO()) as output:
                    def status_only(args, **kwargs):
                        self.assertEqual(args[:2], ["git", "status"])
                        return subprocess.run(args, capture_output=True, text=True, check=True)

                    with patch.object(git, "_execute", side_effect=status_only) as execute:
                        git.send("message")
                    self.assertEqual(len(execute.call_args_list), 1)
                    self.assertIn("nothing to commit", output.getvalue().lower())
                    self.assertIn("tmgit send", output.getvalue())

    def test_tracked_changes_commit_then_push(self):
        with patch.object(git, "_check_if_git"), patch.object(git, "_execute") as execute:
            execute.return_value.stdout = " M tracked.txt"
            git.send("update")
            self.assertEqual([call.args[0] for call in execute.call_args_list[1:]], [
                ["git", "commit", "-am", "update"],
                ["git", "push", "origin", "HEAD"],
            ])

    def test_send_without_message_pushes_directly(self):
        with patch.object(git, "_check_if_git"), patch.object(git, "_execute") as execute:
            git.send(None)
            execute.assert_called_once_with(["git", "push", "origin", "HEAD"])
