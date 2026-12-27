# Scope and feature parity

Roadmap for the ARKlight and FastAPI port. See [implementation status](../implementation/plan.md) for current coverage.

## First usable notebook

A signed-in writer opens Home and sees a composer above their active memos. An empty notebook invites the first entry. Saving adds the server-confirmed memo once. Failed saves keep the text available for retry. Editing preserves Markdown source. Pinning moves a memo above unpinned entries. Archiving moves it to Archived. The writer can restore archived memos and confirm permanent deletion from either list.

Keep the editor, navigation and memo actions keyboard accessible. On narrow screens, stack controls and keep the save action reachable. Distinguish loading, empty results, expired sessions and failed requests. Show only working controls, including a fixed Private audience indicator until other audiences are supported.

## Port map

Paths are relative to [the reference checkout](../../../memos/). Each row adds to the previous milestone.

| Stage | User-visible work | Reference to compare | Exit check |
| --- | --- | --- | --- |
| 1. Private notebook | Sign in/out, Home, detail, Markdown, pin, archive, restore, delete | `web/src/pages/{SignIn,Home,MemoDetail,Archived}.tsx`, `web/src/components/{MemoEditor,MemoView,PagedMemoList}` | Reload and restart preserve edits. Two accounts stay isolated. |
| 2. Organization | Tags, text search, saved views, calendar, locations, map, attachments and export | `filter/`, `core/memoexport/`, `server/api/attachment_service.go`, `web/src/pages/` | A filtered memo agrees across list, calendar and export. A private file requires the same access as its memo. |
| 3. Collaboration | Explore, profiles, Spaces, audiences, share links, comments, relations, reactions and inbox | `web/src/router/routes.ts`, `core/access/`, `proto/api/memo_service.proto`, `core/notification/` | Revoking a link or membership takes effect on the next request. Test direct URLs as well as feeds. |
| 4. Instance management | Signup policy, settings, administration, identity providers and account lifecycle | `core/user/`, `core/instancesetting/`, `core/identityprovider/`, `server/api/auth_service.go` | Disabled users lose access. Verify admin actions separately from feed visibility. |

Before claiming full parity, inventory offline sync, localization, AI and semantic search, integrations, API clients and database drivers against the target upstream revision. Track each as implemented, deferred or intentionally different. The first release assumes a fresh SQLite database and local signup.

## Compatibility decisions

Preserve familiar page URLs where practical. The reference router gives a Space one member timeline at `/spaces/:spaceUid`. It has no separate Space Explore page. Carry the Space through supported collection links.

The reference exposes REST routes and Connect RPC. Matching a URL alone does not preserve field masks, filter expressions, paging or authentication. Decide whether existing clients must work before expanding the [initial API](../foundational/contract.md). If required, capture representative requests and responses and test an adapter against them.

Treat importing existing notebooks as a separate deliverable. Work from a backup into a fresh database. Reconcile authors, resource names, timestamps, audiences, relationships and attachment checksums before switching over. Reject unsupported audiences and report skipped records. Keep the source untouched for rollback.
