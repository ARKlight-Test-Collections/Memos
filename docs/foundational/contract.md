# Personal notebook API

This is the port’s JSON contract, not an implementation of the complete [Memos RPC service](https://github.com/usememos/memos/blob/d45e355df/proto/api/memo_service.proto). See [server.py](../../server.py) and [the local OpenAPI schema](http://127.0.0.1:8871/openapi.json) for the running application.

## Browser session

[Authentication](../../backend/auth.py) uses a session cookie for the notebook UI. Send the matching `Origin` on browser writes, including signup and login. The UI also sends `X-Account` on subsequent notebook requests. The server resolves ownership from the authenticated account.

| Request | Result |
| --- | --- |
| `POST /api/signup` or `POST /api/session` | Send `username` and `password`; receive an ID, username and session cookie. |
| `GET /api/session` | Current ID and username. |
| `DELETE /api/session` | Revoke the session and expire the cookie (204). |

## Memos

| Request | Result |
| --- | --- |
| `GET /api/memos` | `items` and nullable `nextCursor`. Query parameters: `state`, `limit`, `cursor`, `filter`. |
| `GET /api/memos/{uid}` | One owned memo, including archived records. |
| `POST /api/memos` | Create from nonblank `content` (up to 100,000 characters) and optional offset-aware `createTime`. Returns 201. |
| `POST /api/preview` | Render content without saving; return HTML and Markdown metadata. |
| `PATCH /api/memos/{uid}` | Update `content`, `pinned` or `state`. |
| `PATCH /api/memos/{uid}/tasks` | Set `checked` for a zero-based `index`, or omit the index to update all tasks. |
| `POST /api/memos/{uid}/files` | Multipart field `file`, up to 10 MiB. Returns the updated memo. |
| `DELETE /api/memos/{uid}` | Permanently remove the memo and its files (204). |

Lists default to `NORMAL` and 20 entries; `limit` accepts 1–200. Results sort by pinned status, creation time and UID, all descending. Pass `nextCursor` back as `cursor` with the same state and filter. Restart after changing pin or archive state. Filters use the [Python expression evaluator](../../backend/filters.py).

### Example: archive a memo

Create a memo with `POST /api/memos`:

```json
{"content":"Buy **tea** #errands"}
```

The response includes `uid`, `name`, `revision`, `visibility`, `state`, timestamps, derived Markdown fields and `files`. If the returned name is `memos/m7x2` and the revision is `1`, send the following request with the same session and origin:

```http
PATCH /api/memos/m7x2 HTTP/1.1
Content-Type: application/json
If-Match: "1"

{"state":"ARCHIVED"}
```

Use the **returned** revision on the next write. Memo updates, task changes, uploads and deletion require the quoted `If-Match` value. Archived memos accept restoration with `{"state":"NORMAL"}` or deletion. Pin-only changes preserve the content timestamp.

## Other notebook routes

- `GET /api/calendar?today=2026-08-07&period=2024/02/29` returns a calendar model. A year period can include `origin=2024/02/29` to preserve the background day. This endpoint does not return filtered memo counts.
- `GET /api/attachments` lists owned file metadata, including `kind` (Media, Audio or Documents) and `previewable` for thumbnail display. These filename-based hints do not validate file contents; `GET /api/files/{fid}` downloads the bytes.
- `GET /api/locations` lists owned points. `PUT /api/locations/{uid}` accepts latitude and longitude and returns 204. This route checks ownership but does not require `If-Match`.
- [Saved views](../../backend/userdata.py) use `/api/users/{username}/views` for listing and creation, `/{view_id}` appended for individual operations, and `:reorder` for ordering. Use `validateOnly=true` on creation to check an expression without saving.

## Handling errors

Read FastAPI’s `detail` field. Common responses include 400 for invalid filters, 401 for a missing session, 403 for rejected origins, 404 for foreign or missing memos, 409 for stale revisions or invalid transitions, 413 for oversized files, 422 for invalid input and 428 for a missing revision. Preserve unsaved text on conflicts; fetch the current record before retrying.
