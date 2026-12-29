# Contributing

Start with an unchecked [personal notebook task](docs/implementation/plan.md). Keep a patch focused on one workflow. Discuss changes to the [release boundary](docs/proposal/scope.md) before working on later-version features.

## Set up

Follow the [quick start](README.md#quick-start) through the build step. Run the following from the repository root with the same virtual environment active. The browser harness uses POSIX file descriptors and is tested on Linux.

```sh
python -m pip install -r requirements-test.txt
python -m unittest discover -s frontend/tests
python -m unittest discover -s tests
```

The frontend test compiles into a temporary directory. It does **not** refresh `build/` for browser tests. Rebuild after every frontend change. Never edit generated output directly.

## Browser workflows

Install Chromium once for the pinned Python Playwright package, or set `CHROME` to the absolute path of an existing compatible Chromium executable. The tests launch their own loopback server with a temporary database. No running development server is required.

```sh
python -m playwright install chromium
python frontend/build.py
python tests/browser.py
python tests/editor.py
python tests/tasks.py
python tests/library.py
python -m tests.calendar_day
```

Run the smoke test and the scripts relevant to your patch. `library.py` covers views, files, tags and map behavior; the map can request external tiles. Run the calendar-day test as a module so its import of `tests.browser` resolves from the repository root.

## Compare with Memos

Use a locally built [reference executable](https://github.com/usememos/memos/tree/d45e355df) with its release frontend embedded. `MEMOS_REFERENCE` points to the executable, not a URL or a source directory. The harness starts fresh instances, registers accounts and writes test records. Never use a live instance or personal data.

```sh
export MEMOS_REFERENCE=/absolute/path/to/memos
python tests/compare_formatting.py
python tests/compare_lists.py
python tests/compare_tasks.py
python tests/compare_calendar.py
python tests/compare_year.py
```

For a strict visual check, use a new directory for each run:

```sh
capture_dir=$(mktemp -d)
YEAR_CAPTURE="$capture_dir" python tests/compare_year.py
printf 'Screenshots: %s\n' "$capture_dir"
```

This compares picker bounds and lossless PNG bytes for 2024 and 2025 at both widths. Full pages are saved for inspection, not asserted equal. If a comparison fails, inspect the pair, record the browser version and repeat with a new directory. Do not silently relax the assertion or present a matching crop as full-page parity.

**Benchmark:** `python tests/compare_checkpoint.py` uses the same environment and **overwrites** the 12 tracked Home screenshots in `docs/comparison/` (empty, writing and saved at both widths in both apps). Keep the timing table and screenshots from the same run. The older `.cjs` scripts are historical; prefer Python for new coverage.

## Patch checklist

- Start with a Python component or binding. Consult the [ARKlight audit](docs/arklight-audit.md) and explain any required browser effects. Keep each state value under one owner.
- Keep domain rules, authorization and persistence in Python. Preserve owner isolation and revision checks. Use a fresh SQLite file for experiments.
- Add a regression case, including a failure, dismissal or reload where relevant. Run the applicable commands above and `git diff --check`.
- Describe what changed, how to reproduce it, which checks ran and what remains unverified. For UI changes include matching desktop and mobile captures without personal data.
- Update relevant public docs. Do not commit database files, credentials, virtual environments, generated builds or unrelated screenshots. Preserve the [license](LICENSE) and [asset notices](frontend/assets/NOTICE.txt).
