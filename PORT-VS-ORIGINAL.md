# Memos vs. the ARKlight and FastAPI port

27 December 2026 · Original checkout: `d45e355df` · Port: local private notebook checkpoint

**The port can run a private notebook. It is not a drop-in Memos replacement.** The strongest match is the Markdown saved by specific editor actions. The largest visible difference is how much of the first screen goes to navigation and the composer. The largest functional difference is access: the port restricts memos to their owner. The Python-only authoring goal is also unfinished.

## Same account name, same memo, different first screen

Fresh databases, Chromium, 810 px viewport height. The original showed a welcome tour, which I skipped before capturing the timeline. The port went straight to the notebook. These are actual screenshots, not mockups. Open the images for full resolution.

| Original Memos | ARKlight + FastAPI |
| --- | --- |
| ![Original desktop timeline](docs/comparison/original-1280.png) | ![Port desktop timeline](docs/comparison/port-1280.png) |
| ![Original narrow timeline](docs/comparison/original-375.png) | ![Port narrow timeline](docs/comparison/port-375.png) |

At **375 px**, the original starts the first card around y=166. The port starts it around y=468, about **302 px farther down**. Memos collapses navigation into a menu. The port stacks navigation, export, identity, sign-out, tags and search above the composer. The original fits the entire first card above the point where the port's composer begins.

At **1280 px**, Memos has a full-height navigation rail with calendar, views and tags. The port uses three columns, including a right-hand activity grid. The first card starts around y=306 instead of y=130. The port's permanent formatting toolbar, green Save button, absolute timestamps and visible attachment action differ from Memos' compact composer, visibility selector, relative time and New badge.

## Functional comparison

“Matched” refers only to a named side-by-side test. “Partial” means the port implements part of the workflow. Historical results are distinguished from the fresh captures above.

| Area | Original | Port and evidence |
| --- | --- | --- |
| Writing and saving | Rich editor with contextual controls | **Partial.** Textarea with visible Markdown. Both saved and displayed the benchmark entries. Matching saved text does not establish matching selection, clipboard or undo behavior in general. |
| Formatting | Bold, italic, inline code, strike, links, paragraph and line breaks | **Matched outputs:** [11 comparisons](tests/compare_formatting.py), including both strike shortcuts, a partial selection, undo and redo. Simple link edit/remove tested separately on the port. |
| Lists | Bullet, ordered and task items with nesting | **Matched outputs:** [19 comparisons](tests/compare_lists.py) including indentation, exits, checked items and continuation. Mixed types and multi-item selections remain unverified. |
| Task actions | Individual and bulk changes | [Nested checklist fixture](tests/compare_tasks.py) matched persisted Markdown, including exclusion of fenced examples. |
| Memo lifecycle | Detail, edit, pin, archive, restore, delete | **Partial.** [Port smoke test](tests/browser.py) covers the core flow. Historical archive/delete comparisons predate the component refactor. No fresh equivalence claim for menus or dialogs. |
| Drafts | Editing and recovery | [Port tests](tests/editor.py) cover independent local text drafts, reload and conflict choices. Attachment and metadata recovery are incomplete. Drafts remain on the device after sign-out. |
| Files | Attachment management and browsing | **Partial.** Attach up to 10 MiB to an already saved active memo and download as owner. No equivalent attachment library or full composer flow. |
| Discovery | Calendar, map, saved views, filters and semantic search | **Partial.** Search, tags and activity filter the current view. Saved-view APIs exist, but the UI, map, calendar and semantic search do not match. |
| Identity and settings | Account, instance and identity-provider services | **Partial.** Local password/session flow, user endpoints and some instance settings. No equivalent SSO, onboarding or complete administration. |
| Collaboration | Spaces, audiences, shared links, reactions, relations and inbox | **Major gap.** Some Space endpoints exist, but memo access is owner-only. Membership, invitations, audience enforcement and collaboration workflows are incomplete. |
| Integrations | Webhooks and AI services | Webhook configuration endpoints exist. Outbound delivery is incomplete. No equivalent AI service. |

The 30 formatting/list cases above ran at 1280 and 375 px in previous checkpoint runs. They compare stored content, not pixels. The latest run for this report measured the timeline workflow below, not the entire regression suite.

## Performance: keyboard save to visible memo

| Viewport | Original median | Port median | Original p95 | Port p95 |
| --- | ---: | ---: | ---: | ---: |
| 1280 × 810 | 98.2 ms | 36.9 ms | 130.1 ms | 90.2 ms |
| 375 × 810 | 96.4 ms | 38.6 ms | 125.0 ms | 87.5 ms |

The port displayed the new card sooner in this run. [Python Playwright benchmark](tests/compare_checkpoint.py): Chromium 149.0.7827.55, local servers, disposable SQLite databases, original first at each width. One warm-up followed by 20 plain-text saves per app per width. Timing starts just before Ctrl+Enter and stops when Playwright finds a visible article containing the unique text. The p95 is the 19th sorted sample.

This includes automation and rendering delays. It does not isolate database commit time, measure durable storage, simulate a phone CPU or network, or cover large feeds, concurrent users, cold startup or attachments. The port performs fewer product functions. These numbers do not establish general performance parity or a framework speed advantage.

## Architecture and the Python-only goal

| Layer | Original | Port |
| --- | --- | --- |
| Browser | React/TypeScript and a rich editor | [ARKlight Python components](frontend/components/) compiled to static assets. Component macros share the editors; file-local defines share button/menu attributes. |
| Interaction | Rich document model and application client | 626 lines of handwritten JavaScript (now split into [browser modules](frontend/assets/browser/)) and [127 lines of CSS](frontend/assets/memos.css) at this checkpoint. Selection, requests, rendering, drafts and navigation still depend on browser code. These counts exclude generated assets. |
| Server | Go, protobuf service contracts | [FastAPI](server.py) and [Python modules](backend/), custom JSON responses, cookie sessions and revision checks. Original clients cannot be assumed compatible. |
| Storage | SQLite, MySQL, PostgreSQL | Port-specific SQLite schema v2. No verified upstream database import. Never point this build at the original database. |
| Tests | Original project suites | Python unit and Playwright checks, plus older Node comparisons. Prior run: 12 backend tests passed. |

The original declares 98 RPCs across eight service files in `../memos/proto/api/`. The port defines 38 HTTP API handlers, excluding page routes. The port has custom endpoints and aliases; one RPC need not map to one handler. **38/98 is not a completion percentage.** The source inventory also used `../memos/web/src/pages/`, `../memos/store/db/` and the [port contract](docs/foundational/contract.md).

ARKlight development note: `arklight live-streaming --help` documents a subscription that stays active until interrupted or unsubscribed. Use `--status` to inspect it. Optional `--channel` streams a page's live State over SSE. This is development tooling, distinct from saving notebook data or recovering drafts. The benchmark used the compiled site served by FastAPI.

## Reproduce

Follow the [setup instructions](README.md) and install the test dependencies and Chromium. Use an upstream binary with the frontend embedded. Run from the port directory; use the test environment's Python for the browser checks.

```sh
python3 frontend/build.py
export MEMOS_REFERENCE=/absolute/path/to/memos
python tests/compare_checkpoint.py
python tests/compare_formatting.py
python tests/compare_lists.py
python tests/compare_tasks.py
```

The checkpoint script refreshes the four PNGs in `docs/comparison/` and prints timings. Update the table manually if publishing a new run. Keep the port on loopback with disposable data.

## What would close the largest gaps?

1. Match the first screen at both widths. Compare empty, populated and editing states, including the mobile drawer and composer height.
2. Decide how ARKlight should express browser operations currently written in JavaScript. Track handwritten code separately from generated output.
3. Establish access-policy tests before exposing shared data. Cover owner, member, non-member, anonymous, expired share and archived cases.
4. Compare full workflows with the same fixtures, then repeat timing runs with realistic feed sizes and equivalent features.
