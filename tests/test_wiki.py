"""Deterministic unit tests using this package's public license, no chat logs or CLI requests."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/rulepair-wiki"
sys.path.insert(0, str(PLUGIN))
import editor
import history
import hook
import render
import storage
import wiki

TEXT = (ROOT / "LICENSE").read_text().splitlines()
A = TEXT[4]
B = TEXT[5]


def row(text=A, day=1, host="codex"):
    return dict(
        id=str(day),
        session="local",
        host=host,
        start=day * 86400000 - 1000,
        end=day * 86400000,
        q=text,
        a=TEXT[6],
    )


def claim(text=A, **args):
    return dict(
        dict(
            turn=1,
            side="q",
            quote=text,
            kind="decision",
            topic="MIT",
            section="Terms",
            summary=text,
            replaces=None,
        ),
        **args,
    )


class TestWiki(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.root = self.base / "source"
        self.root.mkdir()
        env = patch.dict(
            os.environ,
            dict(
                RULEPAIR_HOME=str(self.base / "data"),
                RULEPAIR_INTERNAL="0",
                RULEPAIR_DISABLED="0",
            ),
        )
        env.start()
        self.addCleanup(env.stop)
        self.p = storage.directory(self.root)
        self.s = storage.load(self.p)
        editor.apply(self.s, [row()], [claim()], "codex", set())

    def test_exact_source_and_author(self):
        for entry in (
            claim(B, side="a"),
            claim(TEXT[7]),
            claim(B, kind="observation"),
            claim(B, turn=0),
        ):
            with self.assertRaises(RuntimeError):
                editor.apply(self.s, [row(B, 2)], [entry], "claude", set())
        self.assertEqual(len(self.s["notes"]), 1)

    def test_privacy_and_redaction(self):
        self.assertIsNone(editor.clean_pair("password: " + A, B))
        self.assertIsNone(editor.clean_pair(A, "<system>" + B))
        self.assertEqual(history.privacy("user@example.org"), "[email]")
        self.assertIsNone(editor.clean_pair("/clear", A))
        self.assertIsNone(editor.clean_pair(A, ""))

    def test_verified_replacement(self):
        with patch.object(
            editor,
            "model",
            side_effect=[
                [claim(B, replaces="S0001")],
                [dict(id=0, relation="replaces")],
            ],
        ):
            result = editor.process(self.s, [row(B, 2, "claude")], "claude")
        self.assertEqual(result["revised"], 1)
        self.assertEqual(
            [n["id"] for n in editor.ranked(self.s["notes"], A + " " + B)], ["S0002"]
        )
        book = render.compile_book("public", self.s)
        self.assertEqual(book["revisions"], ["S0002"])
        self.assertEqual(book["notes"][0]["successor"], "S0002")
        self.assertEqual(book["articles"][0]["notes"], ["S0002"])

    def test_independent_check_blocks_complements(self):
        for result in ("compatible", "uncertain", "unrecognized"):
            s = storage.load(self.p)
            editor.apply(s, [row()], [claim()], "codex", set())
            with patch.object(
                editor,
                "model",
                side_effect=[
                    [claim(B, replaces="S0001")],
                    [dict(id=0, relation=result)],
                ],
            ):
                stats = editor.process(s, [row(B, 2)], "codex")
            self.assertEqual(stats["revised"], 0)
            self.assertTrue(all(not n["withdrawn"] for n in s["notes"]))

    def test_historical_order_and_speaker_may_not_be_overridden(self):
        for data, entry in [
            (row(B, 1), claim(B)),
            (row(B, 2), claim(TEXT[6], side="a", kind="observation")),
        ]:
            entry["replaces"] = "S0001"
            editor.apply(self.s, [data], [entry], "claude", {"S0001"})
        self.assertFalse(self.s["notes"][0]["withdrawn"])

    def test_render_escapes_html_and_checksums(self):
        render.render(self.p, "</script><b>&", self.s)
        base = self.p / "Wiki"
        page = (base / "index.html").read_text()
        self.assertNotIn("</script><b>", page)
        self.assertIn("connect-src 'none'", page)
        for line in (base / "SHA256SUMS").read_text().splitlines():
            check, file = line.split("  ", 1)
            self.assertEqual(
                hashlib.sha256((base / file).read_bytes()).hexdigest(), check
            )
            self.assertEqual((base / file).stat().st_mode & 0o077, 0)

    def test_one_exact_root_and_no_recursion(self):
        ask = dict(
            hook_event_name="UserPromptSubmit",
            session_id="t",
            cwd=str(self.root),
            prompt=A,
        )
        storage.save(self.p / "state.json", self.s)
        self.assertEqual(hook.handle("claude", ask), {})
        storage.save(self.p / "enabled.json", dict(enabled=True, auto=False, since=1))
        other = self.root / "inner"
        other.mkdir()
        self.assertEqual(hook.handle("claude", {**ask, "cwd": str(other)}), {})
        with patch.dict(os.environ, RULEPAIR_INTERNAL="1"):
            self.assertEqual(hook.handle("claude", ask), {})
        self.assertIn(
            "S0001",
            hook.handle("claude", ask)["hookSpecificOutput"]["additionalContext"],
        )
        stop = dict(
            hook_event_name="Stop",
            session_id="t",
            cwd=str(self.root),
            last_assistant_message=B,
        )
        hook.handle("claude", stop)
        hook.handle("claude", stop)
        self.assertEqual(len(list((self.p / "queue").glob("*.json"))), 1)
        with patch.object(editor, "model", return_value=[]):
            wiki.queue(self.p, self.root, True)
        self.assertFalse(list((self.p / "queue").glob("*.json")))

    def test_duplicate_run_does_not_rebill(self):
        storage.save(self.p / "state.json", self.s)
        with patch.object(
            editor, "model", side_effect=AssertionError("Unexpected model call")
        ):
            wiki.update(self.p, self.root, [row()], "codex")
        self.assertEqual(len(storage.load(self.p)["seen"]), 1)

    def test_manifest_and_hook_commands(self):
        for file in ("plugin.json", ".claude-plugin/plugin.json"):
            manifest = json.loads((PLUGIN / file).read_bytes())
            self.assertEqual(manifest["version"], wiki.VERSION)
            self.assertEqual(manifest["name"], PLUGIN.name)
        for file in ("codex.json", "hooks.json"):
            hooks = json.loads((PLUGIN / "hooks" / file).read_bytes())["hooks"]
            self.assertEqual(set(hooks), {"UserPromptSubmit", "Stop"})
        for host in ("codex", "claude"):
            cmd = [sys.executable, "-IB", str(PLUGIN / "hook.py"), host]
            self.assertEqual(
                json.loads(subprocess.check_output(cmd, input=b"{invalid")), {}
            )


if __name__ == "__main__":
    unittest.main()
