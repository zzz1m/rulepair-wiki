"""Offline checks for the complete project setup path, with no credentials or chats."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "plugins/rulepair-wiki")]
import storage
import wiki

import project_setup as setup


class ProjectSetupTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.project = self.base / "sample repo"
        self.project.mkdir()
        self.store = self.base / "store"
        env = patch.dict(os.environ, RULEPAIR_HOME=str(self.store))
        env.start()
        self.addCleanup(env.stop)

    def test_refuse_wrong_root_before_install(self):
        for p in (ROOT, ROOT / "docs", Path.home(), Path("/")):
            with self.assertRaises(ValueError):
                setup.project_path(p)
        for name in ("one", "two"):
            (self.project / name / ".git").mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "several"):
            setup.project_path(self.project)
        self.assertFalse(self.store.exists())

    def test_temporary_checkout_is_not_indexed_or_modified(self):
        checkout = self.project / "temporary-archive"
        for name in (
            "plugins/rulepair-wiki/plugin.json",
            ".agents/plugins/marketplace.json",
        ):
            marker = checkout / name
            marker.parent.mkdir(parents=True)
            marker.write_text("{}")
        (checkout / ".git").mkdir()
        (self.project / "src" / ".git").mkdir(parents=True)
        self.assertEqual(setup.project_path(self.project), self.project)
        with self.assertRaises(ValueError):
            setup.project_path(checkout)
        with patch.object(wiki, "capture", return_value=[]):
            report = setup.initialize(self.project, "codex")
        page = Path(report["wiki"]).read_text()
        self.assertIn("src/", page)
        self.assertNotIn("temporary-archive", page)
        self.assertTrue(marker.exists())

    def test_select_client(self):
        with patch.dict(os.environ, {"CLAUDECODE": "1"}, clear=True):
            self.assertEqual(setup.select_agent(None, ["codex", "claude"]), "claude")
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(setup.select_agent(None, ["codex"]), "codex")
            with self.assertRaises(ValueError):
                setup.select_agent(None, ["codex", "claude"])

    def test_failed_current_client_stops_before_wiki(self):
        with patch.object(
            setup.install, "install", side_effect=RuntimeError("disabled")
        ):
            with self.assertRaisesRegex(RuntimeError, "not verified"):
                setup.connect(["claude"], "claude")
        self.assertFalse(self.store.exists())

    def test_no_history_produces_a_private_local_page_then_verifies(self):
        (self.project / "src").mkdir()
        (self.project / ".env").touch()
        (self.project / "README.md").write_text(
            "# Example\nAn <example>.\n## Notes\n## password\n"
        )
        (self.project / "alias").symlink_to(ROOT)
        snapshot = sorted(self.project.iterdir())
        with patch.object(wiki, "capture", return_value=[]) as capture:
            result = setup.initialize(self.project, "codex")
            self.assertEqual(result["page"], "project overview")
            page = Path(result["wiki"])
            self.assertEqual(page.stat().st_mode & 0o077, 0)
            self.assertIn("An &lt;example&gt;.", page.read_text())
            data = json.loads((page.parent / "catalog.json").read_text())
            self.assertEqual(data["starter"]["entries"], ["src/", "README.md"])
            self.assertNotIn("password", page.read_text())
            self.assertEqual(data["notes"], [])
            p = storage.directory(self.project, False)
            before = storage.active(p)
            self.assertTrue(before["enabled"] and before["auto"])
            self.assertEqual(setup.initialize(self.project, "codex"), result)
            self.assertEqual(storage.active(p), before)
            capture.assert_called_once()
        self.assertEqual(sorted(self.project.iterdir()), snapshot)

    def test_only_latest_eight_from_current_client(self):
        rows = list(range(22))
        with (
            patch.object(wiki, "capture", return_value=rows) as capture,
            patch.object(
                wiki, "update", return_value={"seen": {}, "notes": []}
            ) as update,
        ):
            setup.initialize(self.project, "claude")
            self.assertEqual(capture.call_args.args[0], self.project)
            self.assertEqual(capture.call_args.args[1].source, "claude")
            self.assertEqual(update.call_args.args[2:], (rows[-8:], "claude"))

    def test_failed_import_can_retry_and_keeps_overview(self):
        with patch.object(
            wiki, "capture", side_effect=[RuntimeError("network"), []]
        ) as capture:
            report = setup.initialize(self.project, "codex")
            self.assertTrue(Path(report["wiki"]).exists())
            self.assertTrue(report["importError"])
            self.assertIsNone(setup.initialize(self.project, "codex")["importError"])
            self.assertEqual(capture.call_count, 2)


if __name__ == "__main__":
    unittest.main()
