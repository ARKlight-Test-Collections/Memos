# Release scope

**Current milestone: a personal notebook.** A writer should be able to use their own memos from sign-in through export without needing a second person, an administrator or a third-party identity provider. This is a target, not a release announcement.

The behavioral reference is [Memos at d45e355df](https://github.com/usememos/memos/tree/d45e355df). Compare the same account state, data, theme, locale, time zone and viewport. When upstream offers optional collaboration, follow its private path. Do not imitate an Explore page with a private Home label or present an audience selector that cannot enforce access.

## In scope now

| Workflow | What completion means |
| --- | --- |
| Start and return | Register locally, sign in, resume, sign out and recover from expiry. Keep account data and drafts isolated across switches. |
| Write and edit | Match the composer, inline editing, Markdown, links, lists, tasks, clipboard, undo and draft recovery. Preserve work on failures and conflicts. |
| Read and organize | Match Home, detail, pinning, tags, search, saved views, archive, restore and confirmed deletion. Follow direct links, Back and Forward. |
| Browse by date | Match calendar navigation, previews, local dates, date-specific creation, drafts and year selection. |
| Keep files and places | Attach, browse and retrieve private files; verify ownership and deletion. Match location selection, map browsing and filtered export. |
| Use the interface | Match layout, assets, themes, keyboard and touch behavior, focus, empty states and errors at desktop and mobile sizes. |

A workflow is complete only when its [acceptance checks](../implementation/plan.md) pass. A matching API response does not prove matching interaction or appearance. Performance is part of each workflow, not a separate claim about framework speed.

## Later versions

- **Collaboration:** Explore, public profiles, shared audiences, share links, Spaces, membership, invitations, comments, relations, reactions and inbox. Establish access tests before exposing any shared content.
- **Instance management:** administrative settings, external identity providers, organization policies and account lifecycle beyond local notebook use.
- **Platform and compatibility:** offline synchronization, full localization, AI and semantic search, webhook delivery, other database engines, upstream clients and database import.

These are deferred, not promised for a specific release. Existing partial routes are not proof that a later feature works. Preserve owner checks and existing data while working on the notebook. Revisit scope explicitly before adding a dependency on a deferred feature.

[Implementation checklist](../implementation/plan.md) · [Comparison evidence](../../PORT-VS-ORIGINAL.md) · [Contributor guide](../../CONTRIBUTING.md)
