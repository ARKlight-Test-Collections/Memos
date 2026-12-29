# Architecture

FastAPI serves a single ARKlight shell and the JSON API on the same origin. See the [run instructions](../../README.md).

- [site.py](../../frontend/site.py) compiles the root page. [home.py](../../frontend/pages/home.py) combines the sidebar, timeline and activity grid. [account.py](../../frontend/components/account.py) defines sign-in and signup. [memo.py](../../frontend/components/memo.py) defines the card template, action menu and shared confirmation dialog. FastAPI also returns the shell at `/archived` and `/memos/{uid}`.
- [timeline.py](../../frontend/components/timeline.py) and [views.py](../../frontend/components/views.py) define search, empty states, the welcome guide and saved-view forms. ARKlight owns text bindings, example expressions, search resets and conditional guide visibility. The browser refreshes the feed after a reset and fills a suggested view title only when the user hasn't supplied one.
- [main.js](../../frontend/assets/browser/main.js) connects browser modules with explicit dependencies. It owns the per-tab session and route state, not a second copy of ARKlight form state. The browser loads native modules without a bundler.
- [markdown.py](../../backend/markdown.py) parses Markdown and derives tags, task state and the card element tree. The browser inserts text as text nodes. A task update sends the requested state and optional zero-based index with the memo revision. FastAPI checks ownership and rewrites the corresponding source markers.
- [server.py](../../server.py) serves the compiled page, runtime and assets together from `build/`. Rebuild after changing a component or asset. Keep the SQLite file outside both static roots.
- SQLite stores users, expiring sessions, memo revisions and attachments. The server checks ownership and write origins. Memo updates, attachment additions and deletions check the revision inside a write transaction.

[editor.py](../../frontend/components/editor.py) expands the MemoEditor component macro twice. The inline copy moves into the active card. File-local ARKlight `# define` directives expand shared button attributes before Python evaluation. The compiler checks component arguments during expansion. Browser storage and network operations still run through the browser modules.

A successful save replaces the local record with the returned version. A failed write leaves the draft available. Reloading fetches the current account's data again. The original browser-only notebook has no automatic migration.

## Frontend ownership

Start with a Python component for structure and ARKlight bindings for local interaction. Do not duplicate a native action in a click handler. If a browser effect is needed, keep it beside the relevant workflow in [assets/browser](../../frontend/assets/browser/):

| Modules | Responsibility |
| --- | --- |
| main, navigation | Wire dependencies, history, focus, drawer and dismissal behavior |
| account, mutations | Session bootstrap, API requests, revisions and write lifecycle |
| timeline, cards, dom | Filter records, populate compiled card templates and update the DOM |
| editor, formatting | Draft storage, conflicts, selection, native undo and keyboard shortcuts |
| calendar, views, attachments, map | Route-specific data, interaction and rendering |

The folder describes current ownership, not a list of features ARKlight can never support. Revisit it when the compiler changes. In particular, calendar cells, view management rows and attachment tiles still use imperative rendering. Check native list rendering and event support before expanding them.

For each frontend change, a separate low-reasoning reviewer checks native alternatives and names one failure case to cover. Run the compiler tests against a clean output directory and the affected Python Playwright tests. In particular, a reset must update the feed as well as the input, and selecting an expression must preserve a user-supplied title.

The current design reads the entire notebook at sign-in. Measure larger datasets before drawing conclusions from the [small notebook benchmark](../../tests/compare.cjs).
