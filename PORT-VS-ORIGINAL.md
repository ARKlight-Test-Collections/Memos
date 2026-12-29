# Personal notebook: port vs. Memos

Reference: [usememos/memos at d45e355df](https://github.com/usememos/memos/tree/d45e355df). Port checkpoint: `3af5a48`. [Reproduce the comparisons](CONTRIBUTING.md#compare-with-memos).

The port supports a local private notebook. It is not a drop-in client, database or API replacement. This page separates direct comparisons from port-only checks. See the [work queue](docs/implementation/plan.md) for remaining notebook work and [release scope](docs/proposal/scope.md) for deferred features.

## What the tests establish

| Workflow | Evidence | Limit |
| --- | --- | --- |
| Editor formatting and lists | [11 formatting cases](tests/compare_formatting.py) and [19 list cases](tests/compare_lists.py) matched saved Markdown at 1280 and 375 pixels in earlier comparisons. | The port uses a textarea. Visual editing, selection, paste and IME parity remain open. |
| Tasks | [Nested checklist comparison](tests/compare_tasks.py) matched individual and bulk changes, including fenced examples. | One fixture does not cover every Markdown combination. |
| Calendar | [Calendar comparison](tests/compare_calendar.py) checked navigation and responsive previews. [Day tests](tests/calendar_day.py) cover date-specific creation, draft isolation and thumbnails on the port. | Full-page appearance, populated heatmaps and all file types are not verified. |
| Memo lifecycle | [Browser smoke test](tests/browser.py) covers the port’s main create, pin, search, archive, restore and delete path. | Older archive and deletion comparisons predate the current shell. |
| Views, files and map | [Library tests](tests/library.py) cover selected port flows including validation, file listing and location pins. | Not a side-by-side comparison. |
| API and storage | [API tests](tests/test_api.py) cover owner isolation, revisions and pagination. | SQLite schema and JSON contract differ from upstream. No verified import path. |

## Year picker: strict visual comparison

The final [Playwright run](tests/compare_year.py) opened December 2024, selected the month heading and advanced to 2025. It compared the picker’s bounding box and PNG bytes in Chromium with fresh accounts. The same test checks keyboard movement, dismissal, leap-day return and browser history.

| Viewport | 2024 picker crop | 2025 picker crop | Differing pixels in final crops |
| --- | --- | --- | ---: |
| 1280 × 810 | 480 × 403 | 480 × 416 | 0 |
| 375 × 810 | 351 × 498 | 351 × 510 | 0 |

One earlier desktop 2025 run differed at 31 rounded-corner pixels by one color level. The check remains strict. The surrounding pages differ, including navigation, account details and calendar controls. A matching picker does not establish page-wide parity.

## Historical baseline: 27 December 2026

These images **predate the current navigation and calendar work**. Use them to understand the earlier baseline, not to assess today’s Home layout. A fresh comparison of empty, populated and editing states is pending.

| Viewport | Original | Earlier port |
| --- | --- | --- |
| Desktop | [1280 px](docs/comparison/original-1280.png) | [1280 px](docs/comparison/port-1280.png) |
| Mobile | [375 px](docs/comparison/original-375.png) | [375 px](docs/comparison/port-375.png) |

### Keyboard save to visible memo

| Viewport | Original median | Port median | Original p95 | Port p95 |
| --- | ---: | ---: | ---: | ---: |
| 1280 × 810 | 98.2 ms | 36.9 ms | 130.1 ms | 90.2 ms |
| 375 × 810 | 96.4 ms | 38.6 ms | 125.0 ms | 87.5 ms |

The [benchmark](tests/compare_checkpoint.py) used Chromium 149.0.7827.55, local servers and disposable SQLite databases. It measured one warm-up and 20 plain-text saves per width, original first, from Ctrl+Enter to a visible matching article. It includes automation and rendering delays.

These numbers do not measure durable storage, startup, large feeds, uploads, mobile hardware or concurrency. The port does less work and currently loads all memo pages into memory. No general speed or performance parity claim follows from this run.
