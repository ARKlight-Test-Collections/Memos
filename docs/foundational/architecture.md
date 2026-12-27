# Architecture

FastAPI serves a single ARKlight shell and the JSON API on the same origin. See the [run instructions](../../README.md).

- [site.py](../../frontend/site.py) compiles the root page. [home.py](../../frontend/pages/home.py) combines the sidebar, timeline and activity grid. [account.py](../../frontend/components/account.py) defines sign-in and signup. [memo.py](../../frontend/components/memo.py) defines the card and empty-state templates, action menu and shared confirmation dialog. FastAPI also returns the shell at `/archived` and `/memos/{uid}`.
- [memos.js](../../frontend/assets/memos.js) loads the session, reads all pages of active and archived memos and renders the current route. ARKlight binds search text and controls the clear button with a computed value and reset action. The client clones the compiled card for each record, binds API operations and handles local filtering, editing and activity counts. Draft text is stored per account and memo in localStorage. A restored draft carries the original update timestamp for conflict detection.
- [markdown.py](../../backend/markdown.py) parses Markdown and derives tags, task state and the card element tree. The browser inserts text as text nodes. A task update sends the requested state and optional zero-based index with the memo revision. FastAPI checks ownership and rewrites the corresponding source markers.
- [server.py](../../server.py) serves the compiled page, runtime and assets together from `build/`. Rebuild after changing a component or asset. Keep the SQLite file outside both static roots.
- SQLite stores users, expiring sessions, memo revisions and attachments. The server checks ownership and write origins. Memo updates, attachment additions and deletions check the revision inside a write transaction.

[editor.py](../../frontend/components/editor.py) expands the MemoEditor component macro twice. The inline copy moves into the active card. File-local ARKlight `# define` directives expand shared button attributes before Python evaluation. The compiler checks component arguments during expansion. Browser storage and network operations still run through the client script.

A successful save replaces the local record with the returned version. A failed write leaves the draft available. Reloading fetches the current account's data again. The original browser-only notebook has no automatic migration.

The current design reads the entire notebook at sign-in. Measure larger datasets before drawing conclusions from the [small notebook benchmark](../../tests/compare.cjs).
