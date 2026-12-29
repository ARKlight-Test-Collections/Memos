# What can move into ARKlight?

**Decision:** move static interface elements first. Keep one owner for each piece of state. Moving business rules to FastAPI is useful Python work, but it is not the same as making the frontend native to ARKlight.

This review covers all 16 handwritten modules in [assets/browser](../frontend/assets/browser/) at `3af5a48` with ARKlight 0.70.2. It is a source audit, not a completed migration. The 1,357 lines exclude compiled assets and are not a target to cut at the expense of behavior.

## Implemented since the audit

- [Attachment templates](../frontend/components/attachment_view.py) own the filters, empty state, month headings and tiles. FastAPI now supplies `kind` and `previewable` for the library. The browser still groups by local month and fills private links.
- [Map templates](../frontend/components/map_view.py) own the frame, controls, attribution, picking hint and empty state. Browser code handles map gestures, tiles and geolocation.
- [View templates](../frontend/components/views.py) cover the Manage heading and both kinds of saved-view rows. The title fallback remains a guarded browser write so examples never overwrite a custom title.
- [Sidebar templates](../frontend/components/sidebar.py) supply the activity buttons, tag controls and counts. The New badge and missing-memo message are also compiled in Python.

The table below records the original assessment. The remaining migration candidates need behavior checks, especially shared menu dismissal and draft persistence.

## What already works

- [Home](../frontend/pages/home.py) declares page state and derives a trimmed search term. [Timeline](../frontend/components/timeline.py) uses `Bind.model`, `Show` and native reset and guide actions. Resetting text does not itself refresh the filtered feed.
- [Saved views](../frontend/components/views.py) generate the four example buttons in Python. `Action.set` writes the filter. The browser only supplies a suggested title when the input is empty.
- [Editor](../frontend/components/editor.py) expands a component macro for create and inline edit. File-local `# define` directives share attributes. They expand at compile time; they do not handle events or fetch records.
- [Cards](../frontend/components/memo.py) and [calendar](../frontend/components/calendar_view.py) use compiled templates. Browser code fills them from private records and manages focus.

## Module decisions

Paths below are relative to [the browser directory](../frontend/assets/browser/). “Move” describes candidates, not behavior already shipped.

| Module | Move or investigate | Keep in the browser for now |
| --- | --- | --- |
| `attachments.js` | Move category controls, empty state and tile shells to ARKlight. Return file kind and thumbnail eligibility from Python. | Resolve private downloads, fill rows and group by local month. |
| `map.js` | Compile the frame, controls, empty message and attribution. | Tile placement, projection, pan, zoom, clustering and permission results. |
| `views.js` | Compile management rows. Prototype binding the title alongside the filter. | Preserve custom titles, delayed response guards, validation and cursor loading. |
| `navigation.js` | Try `Action.toggle_bool` with `Bind.when` for a single menu. | Outside clicks, Escape, drawer focus and accessibility state must stay synchronized. |
| `account.js` | Test media-bound state for system theme and native presentation of sign-in status. | Shared theme preference, session bootstrap, account changes, authenticated requests and expiry. |
| `main.js` | Reuse native reset actions where all dependent filters can be cleared. | History, edit detachment, cross-route state and calendar filter preservation. |
| `timeline.js` | Compile tag and activity row shells. Consider server filtering when the client stops loading the entire notebook. | Current case folding, tag/day/view intersections, immediate updates and precise ordering. |
| `cards.js` | Extend compiled templates for repeated file and menu elements. | Hydrate Markdown trees safely, roll back failed tasks, attach files and restore focus. |
| `dom.js` | Replace ad hoc static elements with templates as each caller changes. | Dynamic callbacks and cancelling the previous notification timer. |
| `editor.js` | Keep labels, control structure and conflict messages in Python components. | Account/day/memo draft keys, conflict checks, focus and late-save guards. |
| `formatting.js` | Compile toolbar configuration and simple presentation. | Selection ranges, IME, native undo, link editing and list keystrokes. No round trip per key. |
| `mutations.js` | Use native status markup; keep revision and transition rules in FastAPI. | Busy state, request headers, multipart uploads, reconciliation and redirects. |
| `calendar.js` | Reuse server titles. Move summaries to Python only when given the same filters and time zone. | Ignore stale responses, switch drafts, manage focus and mount the shared composer. |
| `calendar-previews.js` | Keep excerpt extraction in Python. | Measure available space, fit previews and recover from image errors. |
| `year-picker.js` | Keep the compiled dialog, controls and link templates. | Modal activation, placement, history, RTL and column-aware focus. |
| `year-heatmap.js` | Consider computing path data with calendar summaries. | Create SVG nodes and reflect current filtered activity until equivalent inputs exist. |

## Framework boundaries to recheck on upgrades

These observations come from the installed package’s `arklight/api.py`, `ir/schema.py`, `backend/html/tag_map.py` and `backend/js/`, not from assumptions about future releases.

- `RepeatItem.value()` and `index()` represent a single value and position, not arbitrary record fields or nested Markdown trees. Verify keyed record bindings before replacing the feed.
- `State(persist=True)` scopes storage by page and state name. That does not migrate existing preferences or isolate account, memo and local-date drafts. `PlatformAPI.db` provides storage, not conflict resolution.
- `Action.geolocate` supplies coordinates, not a map redraw. A `Dialog` declaration supplies markup, not positioning and focus behavior. No native inline SVG path template was found in this version.
- A replacement for the API adapter must handle account and revision headers, multipart bodies, 204 responses, errors and stale requests together. A simple request action is insufficient.

## Migration checks and stop conditions

1. **Attachment controls and map shell.** Keep existing IDs and move markup without changing requests. Run `tests/library.py` and compare keyboard order, empty states and screenshots. Keep SVG and video in Media without rendering them as image thumbnails. The current grouping date is the memo creation date.
2. **Saved-view title.** Verify create, edit and delayed loading. A click on Pinned should fill a blank title, but selecting Tagged work must not overwrite “Work”. Do not replace the listener until both writes are proven.
3. **Menu visibility.** Open, dismiss with Escape, reopen with one click, click outside and repeat on mobile. If native state and a manually removed class disagree, keep the current owner until all dismissal paths are wired.
4. **Calendar summaries.** Test a filtered note near local midnight, a date change during save and the [strict picker comparison](../CONTRIBUTING.md). A UTC bucket over all owner records is not equivalent.

For each migration, compile into a fresh directory, check the resulting markup and run the affected browser workflow. Remove the old handler only after its replacement passes. A change that merely hides JavaScript inside generated strings does not meet the Python-first goal.
