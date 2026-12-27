# Implementation status

Compare against the sibling Memos checkout at `d45e355df`. Run tests with disposable databases using the [README](../../README.md). Keep the two applications on separate origins.

| Area | Current coverage |
| --- | --- |
| Private notebook | FastAPI, SQLite, signup, session revocation, owner checks, revision checks and pagination in [test_api.py](../../tests/test_api.py) |
| Writing | Basic Markdown, editing, pinning, search, tags, filtered export and private attachments in [browser.cjs](../../tests/browser.cjs) |
| Tasks | [compare_tasks.py](../../tests/compare_tasks.py) checks saved Markdown after toggling a nested item and both bulk actions in both apps. [tasks.py](../../tests/tasks.py) checks archived tasks, tags and fenced code on the port. |
| Archive and restore | [archive.cjs](../../tests/archive.cjs) compares list and detail destinations, read-only actions and persistence on desktop and mobile |
| Deletion | [delete.cjs](../../tests/delete.cjs) exercises cancellation, focus, modal and button bounds, active and archived deletion, redirects and success feedback. [browser.cjs](../../tests/browser.cjs) checks attachment removal. |
| Performance | [compare.cjs](../../tests/compare.cjs) measures keyboard submission to visible text and checks reload. It does not measure complete feature parity. |

## Remaining comparisons

Check each workflow against the same revision with matching fixtures. Verify cancellation, keyboard focus, errors, reload and mobile layouts. Track visual differences separately from passing behavior assertions.

The rebuilt ARKlight app passed the [Python browser smoke test](../../tests/browser.py) at 1280 and 375 pixels. Pin and unpin, new memo placement, order after reload, search reset, archiving, restoring and confirmed deletion are covered. Repeat the upstream comparisons against this build. The inline editor, draft recovery and task browser checks passed on the port. Task source changes matched upstream. Compare the rest of the editor interactions against upstream. See the [scope](../proposal/scope.md) for the larger organization, sharing and administration backlog.
