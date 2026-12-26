"""Exercise the installer without network, real client profiles, or model calls."""

import contextlib
import hashlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import call, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import install


class TestInstall(unittest.TestCase):
    def setUp(self):
        s = contextlib.ExitStack()
        self.addCleanup(s.close)
        self.home = Path(s.enter_context(tempfile.TemporaryDirectory()))
        self.out = s.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.err = s.enter_context(contextlib.redirect_stderr(io.StringIO()))
        self.invoke = s.enter_context(patch.object(install, "invoke"))
        self.client = s.enter_context(patch.object(install.shutil, "which"))
        self.fetch = s.enter_context(patch.object(install.urllib.request, "urlopen"))
        s.enter_context(patch.object(Path, "home", return_value=self.home))

    def test_published_guide_and_readmes_match_the_installer(self):
        guide = (ROOT / "INSTALL.md").read_text()
        pin = hashlib.sha256((ROOT / "install.py").read_bytes()).hexdigest()
        self.assertIn(f'expected = "{pin}"', guide)
        self.assertRegex(guide, r"zzz1m/rulepair-wiki/[0-9a-f]{40}/install\.py")
        compile(guide.split("<<'PY'\n")[1].split("\nPY\n")[0], "guide", "exec")
        for name in ("README.md", "README.zh-CN.md"):
            prompt = (ROOT / name).read_text().split("```text\n")[1].split("\n```")[0]
            self.assertNotIn("\n", prompt)
            self.assertIn("zzz1m/rulepair-wiki/refs/heads/main/INSTALL.md", prompt)
        install.verify_market(ROOT)

    def test_single_client_or_none(self):
        self.client.side_effect = lambda h: h == "claude"
        with patch.object(install, "install") as run:
            self.assertEqual(install.main([]), 0)
            run.assert_called_once_with("claude", False)
        self.client.side_effect = lambda h: False
        with self.assertRaises(SystemExit) as result:
            install.main(["--release"])
        self.assertNotEqual(result.exception.code, 0)
        self.invoke.assert_not_called()
        self.fetch.assert_not_called()

    def test_partial_failure_is_reported(self):
        with patch.object(
            install, "install", side_effect=[RuntimeError("failed"), None]
        ) as run:
            self.assertEqual(install.main(["both", "--release"]), 1)
            self.assertEqual(
                run.call_args_list, [call("codex", True), call("claude", True)]
            )
        self.assertIn("codex: failed", self.err.getvalue())
        self.assertNotIn("/hooks", self.out.getvalue())

    def test_existing_install_is_verified_without_writes(self):
        self.invoke.side_effect = [
            [{"name": "rulepair", "source": "directory", "path": str(ROOT)}],
            [
                {
                    "id": install.ID,
                    "version": install.VERSION,
                    "scope": "user",
                    "enabled": True,
                    "installPath": str(ROOT / "plugins/rulepair-wiki"),
                }
            ],
        ]
        install.install("claude", True)
        self.assertIn("already installed", self.out.getvalue())
        self.assertEqual(
            self.invoke.call_args_list,
            [
                call("claude", "marketplace", "list", output=True),
                call("claude", "list", output=True),
            ],
        )
        self.fetch.assert_not_called()

    def test_different_marketplace_fails_closed(self):
        self.invoke.return_value = {
            "marketplaces": [
                {
                    "name": "rulepair",
                    "root": str(self.home),
                    "marketplaceSource": {"sourceType": "local"},
                }
            ]
        }
        with self.assertRaises(RuntimeError):
            install.install("codex", True)
        self.invoke.assert_called_once()
        self.fetch.assert_not_called()
        self.assertFalse(list(self.home.iterdir()))

    def test_existing_disabled_plugin_is_not_reenabled(self):
        self.invoke.side_effect = [
            {
                "marketplaces": [
                    {
                        "name": "rulepair",
                        "root": str(ROOT),
                        "marketplaceSource": {"sourceType": "local"},
                    }
                ]
            },
            {
                "installed": [
                    {
                        "pluginId": install.ID,
                        "installed": True,
                        "enabled": False,
                        "version": install.VERSION,
                    }
                ]
            },
        ]
        with self.assertRaisesRegex(RuntimeError, "disabled"):
            install.install("codex", True)
        self.assertEqual(self.invoke.call_count, 2)

    def test_checks_install_result_and_cached_files(self):
        market = [{"name": "rulepair", "source": "directory", "path": str(ROOT)}]
        self.invoke.side_effect = [[], None, market, [], None, []]
        with self.assertRaisesRegex(RuntimeError, "Could not verify"):
            install.install("claude", False)
        self.assertEqual(
            self.invoke.call_args_list[4], call("claude", "install", install.ID)
        )
        target = self.home / "plugin"
        shutil.copytree(ROOT / "plugins/rulepair-wiki", target)
        (target / "hook.py").write_bytes(b"")
        with self.assertRaisesRegex(RuntimeError, "missing or different"):
            install.verify_files("claude", ROOT, {"installPath": str(target)})

    def test_bad_download_is_never_extracted(self):
        self.fetch.return_value.__enter__.return_value.read.return_value = b"corrupt"
        with self.assertRaisesRegex(RuntimeError, "checksum mismatch"):
            install.release()
        self.assertFalse(list(self.home.iterdir()))
        self.invoke.assert_not_called()


if __name__ == "__main__":
    unittest.main()
