import tempfile
import unittest
from contextlib import chdir
from pathlib import Path
from unittest.mock import patch

from typer.testing import CliRunner

from tmgit.apps import config as config_app
from tmgit.apps import sync_app

runner = CliRunner()


class WorkspacePathTests(unittest.TestCase):
    """Issue #16 — workspace paths must be absolute."""

    def test_config_add_rejects_dot(self):
        with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
            with patch.object(config_app, "load_config", return_value={}), patch.object(
                config_app, "_save_config"
            ) as save:
                result = runner.invoke(config_app.app, ["add", "ws", "."])
                self.assertEqual(result.exit_code, 1)
                save.assert_not_called()

    def test_config_add_rejects_dotdot(self):
        with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
            with patch.object(config_app, "load_config", return_value={}), patch.object(
                config_app, "_save_config"
            ) as save:
                result = runner.invoke(config_app.app, ["add", "ws", ".."])
                self.assertEqual(result.exit_code, 1)
                save.assert_not_called()

    def test_config_add_rejects_relative_path(self):
        with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
            Path("repos").mkdir()
            with patch.object(config_app, "load_config", return_value={}), patch.object(
                config_app, "_save_config"
            ) as save:
                result = runner.invoke(config_app.app, ["add", "ws", "repos"])
                self.assertEqual(result.exit_code, 1)
                save.assert_not_called()

    def test_sync_ws_rejects_relative_workspace_path(self):
        with patch.object(
            sync_app, "load_config", return_value={"ws": "./repos"}
        ), patch.object(sync_app.subprocess, "run") as run:
            result = runner.invoke(sync_app.app, ["ws", "ws"])
            self.assertNotEqual(result.exit_code, 0)
            run.assert_not_called()

    def test_sync_ws_accepts_absolute_workspace_path(self):
        with tempfile.TemporaryDirectory() as ws_dir, patch.object(
            sync_app, "load_config", return_value={"ws": ws_dir}
        ), patch.object(sync_app.subprocess, "run") as run, patch.object(
            sync_app, "sync_repo"
        ) as _sync:
            run.return_value.stdout = f"{ws_dir}\n"
            result = runner.invoke(sync_app.app, ["ws", "ws"])
            self.assertEqual(result.exit_code, 0)
            run.assert_called_once()
