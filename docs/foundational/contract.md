# Private memo contract

Current implementation in [server.py](../../server.py). The [upstream memo service](../../../memos/proto/api/memo_service.proto) supplies resource naming and lifecycle conventions. The smaller JSON contract below uses a custom session endpoint, partial updates and revision checks.

## Identity and access

Registration is open. Store password hashes and revocable, expiring session records. Use an opaque HttpOnly, SameSite cookie with Secure enabled over HTTPS. Validate the request origin on browser writes, including login. Return private responses with `Cache-Control: no-store`.

| Request | Success |
| --- | --- |
| POST /api/signup | 200 with new account and session cookie |
| POST /api/session with username and password | 200 with current user and a fresh session cookie |
| GET /api/session | 200 with current user ID and username |
| DELETE /api/session | 204 after revocation and cookie expiry |
| GET /api/memos?state=NORMAL&limit=20 | 200 with `items` and nullable `nextCursor` |
| POST /api/preview | 200 with rendered Markdown, tags and properties |
| PATCH /api/memos/{uid}/tasks | 200 after updating a zero-based task index or all tasks using checked and If-Match |
| POST /api/memos with content | 201 with the created memo |
| GET /api/memos/{uid} | 200 with one owned memo, including archived records |
| PATCH /api/memos/{uid} | 200 with the updated memo |
| DELETE /api/memos/{uid} | 204 after permanent removal of an active or archived memo and its files |
| POST /api/memos/{uid}/files | 200 with updated memo after multipart upload, maximum 10 MiB, requires If-Match |
| GET /api/files/{id} | 200 with the owned attachment as a download |

Resolve the active user for all memo and file requests. Constrain queries by owner before pagination and inside every mutation. Return 401 for invalid sessions, 404 for absent or foreign records, 409 for stale revisions or invalid transitions and 422 for malformed fields. HTTP errors use the FastAPI detail field. Copy a conflicting draft before reloading.

## Example

POST `/api/memos` with `{"content":"Buy **tea** #errands"}` returns a record shaped like this.

```json
{
  "name": "memos/m7x2",
  "content": "Buy **tea** #errands",
  "visibility": "PRIVATE",
  "state": "NORMAL",
  "pinned": false,
  "createTime": "2026-12-27T09:00:00Z",
  "updateTime": "2026-12-27T09:00:00Z",
  "revision": 1
}
```

PATCH `/api/memos/m7x2` with `{"state":"ARCHIVED"}` and `If-Match: "1"` moves it out of Home. The response has revision 2. Restore with `{"state":"NORMAL"}` and `If-Match: "2"`. Require the current quoted revision on PATCH and DELETE. Return 428 when missing. Check it atomically and increment on each successful update.

- Reject blank content. Preserve original Markdown. The Python renderer returns `blocks` as text or nested `[element, attributes, children]` entries, plus `tags` and `property`. The client binds checkbox changes to the task endpoint.
- Accept only content on create. PATCH accepts content, pinned and state. Archived memos allow only restoration or deletion. Keep pin status across restoration.
- Default to NORMAL, support ARCHIVED and order by pinned, creation time and UID descending. Use the last UID as a cursor and resolve its ordering tuple on the server. Accept it as `cursor` with the same state and reapply access checks. Restart pagination after a pin or state change.

## Storage and future audiences

The initial schema uses SQLite user_version 2. Future schema changes need migrations. Give memos a unique UID, an owner foreign key, the fields above except derived HTML, and an index on owner, state and the ordering tuple. Store timestamps in UTC. Keep session expiry and revocation independent of memo rows.

The owner-only rule is temporary. Before enabling PROTECTED, PUBLIC or SPACE, port the cases in [upstream access tests](../../../memos/core/access/memo_test.go). Cover anonymous access settings, inactive creators, Space membership, share expiry and archived records. The [upstream policy](../../../memos/core/access/memo.go) distinguishes named administrator operations from feed visibility. Check related resources independently.
