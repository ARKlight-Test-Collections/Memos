# Personal notebook implementation plan

The [release scope](../proposal/scope.md) defines what belongs in this milestone. Work through one observable workflow at a time. An unchecked box means there is still implementation **or verification** to do.

## Work queue

- [ ] **Home and navigation first.** Capture fresh empty, populated and editing states. Compare the sidebar, mobile drawer, composer, memo actions, typography, theme and keyboard focus. The [old screenshots](../../PORT-VS-ORIGINAL.md) predate the current shell.
- [ ] **Editor fidelity.** Compare selection, paste, IME input, contextual formatting, mixed lists, inline links, undo and redo. The current editor is a textarea. Matching Markdown is only one check.
- [ ] **Recovery and lifecycle.** Compare reloads, account switches, expiry, stale revisions, failure during save, metadata and file drafts. Recheck pin, archive, restore, delete and detail redirects against upstream with Python Playwright.
- [ ] **Organization.** Check tag trees, saved-view validation and ordering, combined filters and export against one shared fixture. Compare results across pages and after edits.
- [ ] **Calendar.** Extend the year-picker comparison to populated heatmaps, short screens, theme changes and today. Verify the surrounding page, date panels, previews and local time boundaries.
- [ ] **Files and map.** Compare composer uploads, file types, interrupted requests, downloads, deletion and location editing. Check denied geolocation and unavailable tiles.
- [ ] **Release review.** Repeat the checks below from clean builds. Document measured differences and any explicit decisions to diverge.

## Acceptance checks for every workflow

1. Specify the starting data, actions, expected state after reload, and one failure or cancellation path. Use two accounts when testing privacy.
2. Prefer ARKlight for interface behavior and Python for domain rules. Check the [browser module audit](../arklight-audit.md) before adding JavaScript.
3. Run the affected [Python tests](../../CONTRIBUTING.md). Compare both applications at 1280×810 and 375×810, including keyboard focus and navigation. Check narrow or short screens when controls can overflow.
4. Compare settled screenshots of the same state. Record cropping, dimensions, changed pixels and any unstable rendering. Report full-page and component results separately.
5. Measure the same action with the same data on both apps. Record browser, hardware, warm-up, sample count, median and p95. Include startup and a larger notebook before claiming overall performance parity.
6. Update the [evidence record](../../PORT-VS-ORIGINAL.md). Separate port-only tests, upstream comparisons and unverified behavior. Do not convert route counts into completion percentages.
