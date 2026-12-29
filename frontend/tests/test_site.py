"""Compile the real entry point with the ARKlight Python compiler."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class NotebookBuild(unittest.TestCase):
    def test_home(self):
        frontend = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            subprocess.run(
                [sys.executable, "build.py", "-o", tmp],
                cwd=frontend, check=True,
            )
            html = (output / "index.html").read_text()
            for asset in ("/styles.css", "/arklight.js", "/assets/calendar.css"):
                self.assertIn(f'"{asset}"', html)
                self.assertTrue((output / asset.lstrip("/")).is_file())
            for name in ("calendar-view", "cal-grid", "cal-panel", "cal-memos"):
                self.assertEqual(html.count(f'id="{name}"'), 1)
            for target in ("editor", "edit-editor"):
                self.assertEqual(html.count(f'aria-controls="{target}"'), 6)
            self.assertEqual(html.count('aria-keyshortcuts="Control+K Meta+K"'), 2)
            self.assertEqual(html.count('role="menuitem"'), 9)
            self.assertNotIn("FORMAT_BUTTON", html)
            self.assertNotIn("MENU_ITEM", html)
            for name in ("sidebar", "editor", "save", "feed", "activity", "auth", "delete-dialog", "memo-templates"):
                self.assertEqual(html.count(f'id="{name}"'), 1)
            for name in ("memos.js", "memos.css"):
                asset = Path("assets") / name
                self.assertIn(f'"/{asset}"', html)
                self.assertEqual((output / asset).read_bytes(), (frontend / asset).read_bytes())
