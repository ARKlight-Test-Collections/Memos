"""Compile the real entry point with the ARKlight Python compiler."""

from pathlib import Path
import re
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
            for asset in ("/styles.css", "/arklight.js", "/assets/calendar.css", "/assets/year-picker.css"):
                self.assertIn(f'"{asset}"', html)
                self.assertTrue((output / asset.lstrip("/")).is_file())
            for name in ("calendar-view", "cal-grid", "cal-panel", "cal-memos",
                         "cal-picker", "year-title", "year-prev", "year-next", "year-months"):
                self.assertEqual(html.count(f'id="{name}"'), 1)
            for name in ("cal-cell", "cal-num", "cal-preview", "cal-month", "month-name"):
                self.assertEqual(html.count(f'class="{name}"'), 1)
            self.assertEqual(html.count('class="cal-weekday"'), 7)
            for name in ("attachment-filters", "attachment-month", "attachment-grid",
                         "attachment-row", "attachment-preview", "attachment-name",
                         "memo-map", "map-zoom-in", "map-zoom-out", "map-locate", "map-empty",
                         "activity-day", "tag-filter", "tag-count", "new-badge", "missing-memo"):
                self.assertEqual(html.count(f'class="{name}"'), 1, name)
            for name in ("view-row", "view-open", "view-delete"):
                self.assertEqual(html.count(f'class="{name}"'), 2, name)
            for target in ("editor", "edit-editor"):
                self.assertEqual(html.count(f'aria-controls="{target}"'), 6)
            self.assertEqual(html.count('aria-keyshortcuts="Control+K Meta+K"'), 2)
            self.assertEqual(html.count('role="menuitem"'), 9)
            self.assertNotIn("FORMAT_BUTTON", html)
            self.assertNotIn("MENU_ITEM", html)
            for name in ("sidebar", "editor", "save", "feed", "activity", "auth", "delete-dialog", "memo-templates"):
                self.assertEqual(html.count(f'id="{name}"'), 1)
            # These interactions belong to the compiled page, not a second JS state store.
            self.assertIn('data-ark-model="viewFilter"', html)
            self.assertEqual(html.count('data-ark-action-state="viewFilter"'), 4)
            self.assertIn('data-ark-action-state="guideOpen"', html)
            self.assertEqual(html.count('data-ark-action-state="searchText"'), 2)
            self.assertIn('<script type="module" src="/assets/browser/main.js">', html)
            for name in ("browser/main.js", "memos.css"):
                asset = Path("assets") / name
                self.assertIn(f'"/{asset}"', html)
                self.assertEqual((output / asset).read_bytes(), (frontend / asset).read_bytes())
            # Check the entire local module graph in a fresh build, not a stale dev directory.
            modules = Path("assets/browser")
            pending = [modules / "main.js"]
            seen = set()
            while pending:
                path = pending.pop()
                if path in seen:
                    continue
                seen.add(path)
                source = (frontend / path).read_text()
                self.assertEqual(source, (output / path).read_text())
                for target in re.findall(r'from "(\./[^"]+\.js)"', source):
                    pending.append(path.parent / target)
            self.assertEqual(seen, {p.relative_to(frontend) for p in (frontend / modules).glob("*.js")})
