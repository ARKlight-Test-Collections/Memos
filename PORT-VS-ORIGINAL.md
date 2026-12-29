# Personal notebook: port vs. Memos

Reference: [usememos/memos at d45e355df](https://github.com/usememos/memos/tree/d45e355df). Home comparison: 29 December 2026. [Reproduce the comparisons](CONTRIBUTING.md#compare-with-memos).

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

## Home comparison

Fresh accounts, same memo and Chromium build. The upstream tour was skipped. Each pair below links to full-resolution screenshots. Counts include every pixel with any RGB difference, including antialiasing. They describe this fixture, not a percentage of feature parity.

| Home state | Desktop (1280 × 810) | Different pixels | Mobile (375 × 810) | Different pixels |
| --- | --- | ---: | --- | ---: |
| Empty | [Original](docs/comparison/original-1280-empty.png) · [Port](docs/comparison/port-1280-empty.png) | 20,217 | [Original](docs/comparison/original-375-empty.png) · [Port](docs/comparison/port-375-empty.png) | 20,302 |
| Writing | [Original](docs/comparison/original-1280-writing.png) · [Port](docs/comparison/port-1280-writing.png) | 20,865 | [Original](docs/comparison/original-375-writing.png) · [Port](docs/comparison/port-375-writing.png) | 20,950 |
| Saved | [Original](docs/comparison/original-1280.png) · [Port](docs/comparison/port-1280.png) | 22,235 | [Original](docs/comparison/original-375.png) · [Port](docs/comparison/port-375.png) | 20,373 |

The composer and first card align at both widths. Remaining differences include inline tag styling while typing, sidebar icons and avatar, and the mobile header. In the saved mobile pair, 16,834 pixels differ by just one green-channel level. The port still uses a textarea rather than a rich editor.

### Keyboard save to visible memo

| Viewport | Original median | Port median | Original p95 | Port p95 |
| --- | ---: | ---: | ---: | ---: |
| 1280 × 810 | 207.9 ms | 70.6 ms | 373.0 ms | 124.2 ms |
| 375 × 810 | 224.9 ms | 62.4 ms | 331.8 ms | 113.1 ms |

The [benchmark](tests/compare_checkpoint.py) used Chromium 149.0.7827.55, local servers and disposable SQLite databases. It measured one warm-up and 20 plain-text saves per width, original first, from Ctrl+Enter to a visible matching article. It includes automation and rendering delays.

These numbers do not measure durable storage, startup, large feeds, uploads, mobile hardware or concurrency. The port does less work and currently loads all memo pages into memory. No general speed or performance parity claim follows from this run.
