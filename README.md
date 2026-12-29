# Memos with ARKlight and FastAPI

A Python-first port of [Memos](https://github.com/usememos/memos/tree/d45e355df). Write Markdown notes, organize them with tags and saved views, and browse them by date. ARKlight compiles the interface, FastAPI serves it alongside the JSON API, and SQLite stores the notebook.

**Current goal: personal notebook parity.** This is a local development demo, not a drop-in Memos server. The editor, layout and file workflows still differ from upstream. Collaboration and platform features are [planned for later versions](docs/proposal/scope.md).

[Try the notebook](#quick-start) · [Feature status](PORT-VS-ORIGINAL.md) · [Roadmap](docs/implementation/plan.md) · [ARKlight audit](docs/arklight-audit.md) · [Contributing](CONTRIBUTING.md)

[![Home with a saved memo in the ARKlight port](docs/comparison/port-1280.png)](PORT-VS-ORIGINAL.md#home-comparison)

[Mobile preview](docs/comparison/port-375.png) · [Compare empty, writing and saved states](PORT-VS-ORIGINAL.md#home-comparison)

## Quick start

Tested with Python 3.12 on Linux. Run these commands from the repository root in a POSIX shell. No Node toolchain or upstream checkout is required to run the port.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python frontend/build.py
python -m uvicorn server:app --host 127.0.0.1 --port 8871
```

Open [127.0.0.1:8871](http://127.0.0.1:8871/), choose **Sign up**, and create a local account. Use 3–40 letters, digits, dots, underscores or hyphens for the username and 8–256 characters for the password. The first account is an administrator. Registration is open; keep the server on loopback.

Try saving `Pack a notebook #travel` with Ctrl+Enter or ⌘+Enter. Click the tag to filter the list, then open the timestamp to see the memo on its own page. See the [notebook guide](docs/notebook.md) for editing, tasks, calendar and files.

## Data and privacy

- The default database is `memos.sqlite` beside `server.py`. To use another file, set `MEMOS_DB` **before** starting the server. Use a writable directory outside `build/`. Never point the port at an upstream Memos database.
- Memos and files are owner-only. Text drafts live in browser storage and can remain after sign-out. Exported Markdown excludes files and is not a database backup.
- Map tiles come from `tile.openstreetmap.org`. Opening the map makes external requests. Local storage does not mean the entire app works offline.

## Development

Rebuild with `python frontend/build.py` after changing components, styles or browser modules, then reload the page. If the server reports a missing `build/` directory, run the build before starting Uvicorn. If Python cannot import `arklight`, check that the environment used for installation is active in this shell.

| I want to… | Start here |
| --- | --- |
| Understand the implementation | [Architecture](docs/foundational/architecture.md) and [private API](docs/foundational/contract.md) |
| Move more UI logic to Python | [ARKlight capability audit](docs/arklight-audit.md) |
| Run tests or compare upstream | [Contributor guide](CONTRIBUTING.md) |
| Pick a task | [Personal notebook checklist](docs/implementation/plan.md) |

## Credits and licensing

This project preserves the [Memos MIT notice](LICENSE). See [asset notices](frontend/assets/NOTICE.txt) for the UI tokens and icons. The generated `arklight.js` runtime is distributed under ARKlight’s separate GPL terms; retain its generated attribution. See the [ARKlight project](https://github.com/ARKlight-Ecosystem/ARKlight) for the compiler and runtime.
