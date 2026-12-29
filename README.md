# Memos with ARKlight and FastAPI

[Port vs. original: screenshots, verified behavior, gaps and timings](PORT-VS-ORIGINAL.md)

Local private notebook prototype. Build the ARKlight shell, then serve it and the API on one origin. Run these commands from this directory with ARKlight installed.

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
python3 frontend/build.py
.venv/bin/uvicorn server:app --host 127.0.0.1 --port 8871
```

Open http://127.0.0.1:8871/ and choose Sign up with a username and password (8+ characters). Registration is open. Keep the server on loopback. The database defaults to memos.sqlite alongside server.py. Set MEMOS_DB to change it. The old browser-only notes remain in localStorage at their original origin and are not imported.

Write a memo with Ctrl/Command+Enter or Save. Click its time to open a detail URL. Search, tags and activity filter the current view. Export Markdown downloads the matching source text without attachments. Attach files up to 10 MiB to saved active notes. Use More → Delete on an active or archived memo. Confirming permanently deletes the memo and its attached files.

Use `- [ ]` and `- [x]` for tasks. Toggle one checkbox or use More → Check all tasks / Uncheck all tasks. Archived tasks are read-only.

In a list, Tab nests an item under its preceding sibling. Shift+Tab moves it back up. Enter on an empty nested item returns to the parent level.

Enter starts a paragraph. Shift+Enter inserts a line break. Ctrl/Cmd+Enter saves. Use Ctrl/Cmd+B, I, E, Shift+X or K on selected text for bold, italic, code, strikethrough or a link.

More → Edit opens the editor inside the memo. The composer and each memo have separate text drafts stored in this browser under your account ID. Cancel discards the edit draft. Reopen Edit after a reload to recover unsaved text. If the memo has changed, choose which version to keep before saving. Drafts remain on this device after logout.

Open Calendar to browse months or go straight to a day, for example `/calendar/2024/02/29`. Saving there uses the selected local date with the current time of day. Home and each calendar date have separate drafts in this browser.

Select the month heading to open the year picker, or visit `/calendar/2024`. Use the arrow keys, Home or End to move between months, Enter to choose one, and Escape to return to the original month and day.

Calendar previews use the available cell height. A single memo can show multiple lines; busy days show first lines in chronological order and a count of additional previews. Narrow cells show a compact mark or photo. Open a date to read the full memos.

## Verification

Use disposable databases. Browser tests create accounts and notes. The comparison also provisions an administrator on a fresh upstream instance. Never point it at real data.

```sh
.venv/bin/pip install -r requirements-test.txt
python3 -m unittest discover -s frontend/tests
.venv/bin/python -m unittest discover -s tests
.venv/bin/python -m playwright install chromium
.venv/bin/python tests/browser.py
.venv/bin/python tests/editor.py
.venv/bin/python -m tests.calendar_day
MEMOS_REFERENCE=/absolute/path/to/memos .venv/bin/python tests/compare_calendar.py
MEMOS_REFERENCE=/absolute/path/to/memos .venv/bin/python tests/compare_year.py
MEMOS_REFERENCE=/absolute/path/to/memos .venv/bin/python tests/compare_formatting.py
MEMOS_REFERENCE=/absolute/path/to/memos .venv/bin/python tests/compare_lists.py
.venv/bin/python tests/tasks.py
```

Set `YEAR_CAPTURE` to a fresh output directory on the year comparison command to save the full pages and picker crops. It checks exact picker PNGs and bounding boxes for 2024 and 2025 at 1280×810 and 375×810. Full pages are for inspection; they include different accounts. Chromium can occasionally vary rounded corner antialiasing by one color level.

The Python browser check starts its own FastAPI subprocess with a disposable SQLite database on Linux. Set CHROME to reuse an installed Chromium binary. To compare persisted task changes at both widths, run `MEMOS_REFERENCE=/absolute/path/to/memos .venv/bin/python tests/compare_tasks.py` with the upstream executable built with its embedded frontend. This launches a fresh reference database at each width. For the older Node-based comparisons use the following commands.

```sh
npm install --no-save playwright-core
npx playwright-core install chromium
node tests/browser.cjs
node tests/compare.cjs
```

For the focused archive/restore comparison, run disposable port and upstream servers on 8881 and 8882 respectively, with registration enabled. Run `node tests/archive.cjs` for desktop or `WIDTH=375 node tests/archive.cjs` for mobile. It creates one user per server and checks the More menu, detail redirects, list behavior and persistence.

Run `node tests/delete.cjs` against the same disposable pair for deletion. Set `WIDTH=375` for mobile and `BASE_URL` to override the port URL.

The save benchmark needs the port on 8871 and a fresh upstream instance on 8872 with its release frontend embedded. CHROME can override the browser executable. Both runs use Chromium at 1280×810, one warmup and 20 Ctrl+Enter saves, timed until the matching text appears, followed by a reload check. Results include Playwright scheduling and DOM lookup. This is a small notebook test. The port loads all pages into memory and renders the full filtered list.

## Scope

The private workflow and parts of organization are implemented. The Python API now includes Markdown preview, task updates, filtering, saved views and basic Space and profile routes. The browser displays a structured tree from the Python Markdown renderer. See [ChatGPT.xml](ChatGPT.xml) for the current checkpoint. Shared audiences, Spaces, administration, offline sync, full-text indexing, upstream client compatibility and other items in the [port map](docs/proposal/scope.md) remain open. The design documents describe targets.

## Project notes

[Implementation status](docs/implementation/plan.md) · [Architecture](docs/foundational/architecture.md) · [API contract](docs/foundational/contract.md)

The [Memos MIT notice](LICENSE) is preserved. The compiler-generated `arklight.js` runtime retains ARKlight's own GPL terms and attribution.
