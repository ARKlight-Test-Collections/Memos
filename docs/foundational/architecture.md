# Architecture

[FastAPI](../../server.py) serves a compiled ARKlight page and JSON routes on the same origin. SQLite stores account and notebook data. No frontend development server or JavaScript bundler is needed.

## Build and routing

[The build script](../../frontend/build.py) compiles [site.py](../../frontend/site.py) into `build/`. It makes the stylesheet and runtime paths absolute so direct links load the same assets as Home. The build is generated and ignored by Git.

[Home](../../frontend/pages/home.py) declares page state, loads styles and starts [main.js](../../frontend/assets/browser/main.js). FastAPI returns the shell at `/`, `/archived`, `/memos/{uid}`, `/views`, `/attachments`, `/map` and calendar routes. The browser resolves the current view and handles history changes. New deep links need both a server route and browser routing.

## How a memo reaches the screen

1. [Account bootstrap](../../frontend/assets/browser/account.js) resumes a session and follows each cursor for active and archived memos. The API is paginated; **the browser still loads the whole notebook**.
2. [Timeline](../../frontend/assets/browser/timeline.js) combines the selected view, text, tag and date filters. [Cards](../../frontend/assets/browser/cards.js) populate compiled templates from the structured output of [the Python Markdown renderer](../../backend/markdown.py).
3. The [editor component](../../frontend/components/editor.py) is compiled twice, for creation and inline editing. Browser code handles selections and stores text drafts by account and editing context. Drafts are separate from SQLite data.
4. [Mutations](../../frontend/assets/browser/mutations.js) send the request and reconcile the server response with local state. The [private API](contract.md) checks ownership and revisions. Keep the submitted draft available on failure and avoid clearing a different draft after navigation.

## Calendar

The browser supplies the local date, route period and optional picker origin. [Python](../../backend/calendar_view.py) resolves the period, month weeks and background date. [ARKlight](../../frontend/components/calendar_view.py) defines the header, weekdays, templates and dialog. Browser modules group filtered memos by local day, measure preview space, draw activity marks and manage focus and history.

## Where a change belongs

| Concern | Location |
| --- | --- |
| Structure, labels, local bindings and compile-time reuse | [Python components](../../frontend/components/) and [page state](../../frontend/pages/home.py) |
| Colors, geometry and responsive layout | [Styles and assets](../../frontend/assets/) |
| Device APIs, selection, measurements and request lifecycle | [Browser modules](../../frontend/assets/browser/) |
| Markdown, validation, filtering, authorization and persistence | [Backend](../../backend/) and [server.py](../../server.py) |

Check the [ARKlight audit](../arklight-audit.md) before extending browser code. Keep SQLite outside the static output. [Database initialization](../../backend/database.py) runs when the server module is imported, so configure `MEMOS_DB` before starting a process.
