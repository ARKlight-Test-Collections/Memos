"""Personal memo views, notification inbox, and webhook configuration."""

import base64
import binascii
import ipaddress
import json
import re
import secrets
import sqlite3
import uuid
from contextlib import contextmanager
from typing import Annotated, Any
from urllib.parse import urlsplit

from fastapi import APIRouter, Body, Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from . import filters, markdown
from .auth import current, user_resource
from .database import connection


class _PreconditionFailed(HTTPException):
    def __init__(self, message):
        super().__init__(400, message)


class _UserDataRoute(APIRoute):
    """Match the gateway's status envelope and never cache private data."""

    def get_route_handler(self):
        handle = super().get_route_handler()

        async def route(request):
            try:
                response = await handle(request)
            except RequestValidationError:
                # In particular, do not echo an invalid request containing a secret.
                response = JSONResponse({"code": 3, "message": "invalid request", "details": []}, 400)
            except HTTPException as exc:
                codes = {400: 3, 401: 16, 403: 7, 404: 5, 409: 10, 429: 8}
                code = 9 if isinstance(exc, _PreconditionFailed) else codes.get(exc.status_code, 13)
                response = JSONResponse({"code": code, "message": exc.detail, "details": []},
                                        exc.status_code, headers=exc.headers)
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
            return response

        return route


router = APIRouter(route_class=_UserDataRoute)
_VIEWS = "/api/users/{username}/views"
_HOOKS = "/api/users/{username}/webhooks"
_NOTIFICATIONS = "/api/users/{username}/notifications"
DB = Annotated[sqlite3.Connection, Depends(connection)]


def init(db: sqlite3.Connection) -> None:
    """Install the user-owned tables without committing the caller's transaction."""
    db.execute("""
        CREATE TABLE IF NOT EXISTS memo_views(
            id TEXT PRIMARY KEY, owner INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title TEXT NOT NULL, filter TEXT NOT NULL, icon TEXT, position INTEGER NOT NULL
        )""")
    db.execute("CREATE INDEX IF NOT EXISTS views_by_owner ON memo_views(owner, position)")
    db.execute("""
        CREATE TABLE IF NOT EXISTS user_webhooks(
            id TEXT PRIMARY KEY, owner INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            displayName TEXT NOT NULL, url TEXT NOT NULL, signingSecret TEXT NOT NULL
        )""")
    db.execute("CREATE INDEX IF NOT EXISTS webhooks_by_owner ON user_webhooks(owner)")
    db.execute("""
        CREATE TABLE IF NOT EXISTS inbox(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            receiver INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            type TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'UNREAD',
            memo TEXT REFERENCES memos(uid) ON DELETE CASCADE,
            relatedMemo TEXT REFERENCES memos(uid) ON DELETE CASCADE,
            space TEXT, reaction TEXT,
            createTime TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
        )""")
    db.execute("CREATE INDEX IF NOT EXISTS inbox_by_receiver ON inbox(receiver, createTime DESC, id DESC)")
    db.execute("CREATE INDEX IF NOT EXISTS inbox_by_memo ON inbox(memo)")
    db.execute("CREATE INDEX IF NOT EXISTS inbox_by_parent ON inbox(relatedMemo)")


def _owner(username: str, request: Request, db: DB, user=Depends(current)) -> dict:
    """Resolve the username (never the numeric ID). There is no admin override."""
    if not user or user["state"] != "NORMAL":
        raise HTTPException(401, "user not authenticated")
    if username != user["username"]:
        target = db.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
        if not target:
            # Only the view collection reports an unknown parent as NotFound.
            path = request.scope["route"].path
            if path in (_VIEWS, _VIEWS + ":reorder"):
                raise HTTPException(404, "user not found")
            raise HTTPException(400, "invalid user name: user not found")
        if target["id"] != user["id"]:
            raise HTTPException(403, "permission denied")
    return user


Owner = Annotated[dict, Depends(_owner)]


def _object(body: Any = Body(None)) -> dict:
    if not isinstance(body, dict):
        raise HTTPException(400, "request body must be an object")
    return body


Payload = Annotated[dict, Depends(_object)]


def _string(body: dict, field: str) -> str:
    value = body.get(field)
    if value is None:
        return ""
    if not isinstance(value, str):
        raise HTTPException(400, f"{field} must be a string")
    return value


def _mask(request: Request, body: dict) -> list[str]:
    """The REST gateway infers the mask from PATCH fields unless a query mask overrides it."""
    query = request.query_params
    explicit = query.get("updateMask", query.get("update_mask"))
    if explicit is not None:
        return explicit.split(",") if explicit else []
    paths = []
    for field, value in body.items():
        if field == "icon" and isinstance(value, dict) and value:
            paths.extend(f"icon.{part}" for part in value)
        else:
            paths.append(field)
    return paths


def _not_found_if_missing(row, resource: str):
    if row is None:
        raise HTTPException(404, f"{resource} not found")
    return row


@contextmanager
def _transaction(db, *, write=True):
    """Keep read/check/write operations atomic, respecting caller-owned transactions."""
    if not db.in_transaction:
        with db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield
        return
    db.execute("SAVEPOINT userdata")
    try:
        yield
    except BaseException:
        db.execute("ROLLBACK TO userdata")
        raise
    finally:
        db.execute("RELEASE userdata")


# Saved memo views


def _view_icon(icon, path: str) -> str | None:
    if icon is not None and not isinstance(icon, dict):
        raise HTTPException(400, "invalid icon: view icon must specify emoji or lucide")
    if path != "icon" and not (icon or {}).get(path.split(".")[1]):
        raise HTTPException(400, f"{path} is in the update mask but not in the request")
    if icon is None:
        return None
    values = {k: _string(icon, k) for k in ("emoji", "lucide") if icon.get(k) is not None}
    if len(values) != 1:
        raise HTTPException(400, "invalid icon: view icon must specify emoji or lucide")
    if "emoji" in values:
        if not markdown._EMOJI.fullmatch(values["emoji"]):
            raise HTTPException(400, "invalid icon: icon must contain one fully qualified emoji")
    else:
        name = values["lucide"]
        if not 1 <= len(name.encode("utf-8")) <= 128:
            raise HTTPException(400, "invalid icon: icon name must contain 1 to 128 bytes")
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
            raise HTTPException(400, "invalid icon: icon name must use lowercase kebab-case")
    return json.dumps(values)


def _view_fields(body: dict, paths: list[str]) -> dict:
    if not paths:
        raise HTTPException(400, "update mask is required")
    result = {}
    for path in paths:
        if path == "title":
            title = _string(body, path)
            if not title:
                raise HTTPException(400, "title is required")
            result[path] = title
        elif path == "filter":
            value = _string(body, path)
            if not value:
                raise HTTPException(400, "invalid filter: filter cannot be empty")
            try:
                filters.compile_filter(value)
            except ValueError as exc:
                raise HTTPException(400, f"invalid filter: failed to compile filter: {exc}") from exc
            result[path] = value
        elif path in ("icon", "icon.emoji", "icon.lucide"):
            result["icon"] = _view_icon(body.get("icon"), path)
        else:
            raise HTTPException(400, f"unsupported update mask path: {path}")
    return result


def _view(row, username: str) -> dict:
    result = {"name": f"users/{username}/views/{row['id']}", "title": row["title"], "filter": row["filter"]}
    if row["icon"] is not None:
        result["icon"] = json.loads(row["icon"])
    return result


@router.get(_VIEWS)
def list_memo_views(db: DB, user: Owner):
    rows = db.execute("SELECT * FROM memo_views WHERE owner=? ORDER BY position", (user["id"],))
    return {"memoViews": [_view(row, user["username"]) for row in rows]}


@router.get(_VIEWS + "/{view_id}")
def get_memo_view(view_id: str, db: DB, user: Owner):
    row = db.execute("SELECT * FROM memo_views WHERE owner=? AND id=?", (user["id"], view_id)).fetchone()
    return _view(_not_found_if_missing(row, "memo view"), user["username"])


@router.post(_VIEWS)
def create_memo_view(request: Request, db: DB, user: Owner, body: Payload):
    query = request.query_params
    validate = query.get("validateOnly", query.get("validate_only", "false"))
    if validate not in ("true", "True", "TRUE", "1", "t", "T", "false", "False", "FALSE", "0", "f", "F"):
        raise HTTPException(400, "invalid validate_only")
    fields = _view_fields(body, ["title", "filter", "icon"])
    fields["id"] = str(uuid.uuid4())
    if validate.lower() not in ("t", "true", "1"):
        with _transaction(db):
            db.execute("""
                INSERT INTO memo_views(id, owner, title, filter, icon, position)
                SELECT :id, :owner, :title, :filter, :icon, coalesce(max(position), -1) + 1
                FROM memo_views WHERE owner=:owner""", {**fields, "owner": user["id"]})
    return _view(fields, user["username"])


@router.post(_VIEWS + ":reorder")
def reorder_memo_views(db: DB, user: Owner, body: Payload):
    names = body.get("names", [])
    if not isinstance(names, list):
        raise HTTPException(400, "names must be a list")
    prefix = f"users/{user['username']}/views/"
    ids = []
    for name in names:
        if not isinstance(name, str):
            raise HTTPException(400, "names must contain strings")
        view_id = name.removeprefix(prefix)
        if not view_id or "/" in view_id or not name.startswith(prefix):
            raise HTTPException(400, f"invalid memo view name: {name}")
        ids.append(view_id)

    owner = user["id"]
    with _transaction(db):
        existing = {row["id"] for row in db.execute(
            "SELECT id FROM memo_views WHERE owner=?", (owner,))}
        if len(ids) != len(existing) or set(ids) != existing:
            raise _PreconditionFailed("names must list each of the user's memo views exactly once")
        db.executemany("UPDATE memo_views SET position=? WHERE owner=? AND id=?",
                       ((position, owner, key) for position, key in enumerate(ids)))
        return list_memo_views(db, user)


# Webhooks are configuration only. Never resolve a hostname or connect in this
# module. Any future delivery client must check every resolved address at dial time.
_RESERVED = tuple(map(ipaddress.ip_network, (
    "0.0.0.0/8", "127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12",
    "192.168.0.0/16", "100.64.0.0/10", "169.254.0.0/16",
    "::/128", "::1/128", "fc00::/7", "fe80::/10",
)))


def _webhook_url(raw: str) -> str:
    url = raw.strip()
    if not url:
        raise HTTPException(400, "webhook URL is required")
    try:
        parsed = urlsplit(url)
        host = (parsed.hostname or "").removesuffix(".")
        if (not host or parsed.port == 0 or "\\" in parsed.netloc or "%" in host
                or re.search(r"[\x00-\x20\x7f]|%(?![0-9a-fA-F]{2})", url)):
            raise ValueError
        host = host.encode("idna").decode("ascii").lower()
    except ValueError:
        raise HTTPException(400, "invalid webhook URL") from None
    if parsed.scheme not in ("http", "https"):
        raise HTTPException(400, "webhook URL must use http or https scheme")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        # Disallow noncanonical numeric forms some resolvers interpret as IPs.
        if (len(host) > 253 or re.fullmatch(r"(?:0x[a-f0-9]+|[0-9]+)(?:\.(?:0x[a-f0-9]+|[0-9]+))*", host)
                or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                       for label in host.split("."))):
            raise HTTPException(400, "invalid webhook URL hostname") from None
        blocked = host in ("localhost", "localhost.localdomain", "ip6-localhost") or host.endswith(".localhost")
    else:
        if isinstance(address, ipaddress.IPv6Address):
            address = address.ipv4_mapped or address
        blocked = any(address in network for network in _RESERVED)
    if blocked:
        raise HTTPException(400, "webhook URL must not resolve to a reserved or private IP address")
    return url


def _secret(raw: str) -> str:
    secret = raw.strip()
    if re.search(r"[^\x20-\x7E]", secret):
        raise HTTPException(400, "signing secret contains invalid character")
    if secret.startswith("whsec_"):
        try:
            base64.b64decode(secret[6:], validate=True)
        except binascii.Error:
            raise HTTPException(400, "signing secret has whsec_ prefix but is not valid base64") from None
    return secret


def _webhook(row, username: str) -> dict:
    return {
        "name": f"users/{username}/webhooks/{row['id']}",
        "displayName": row["displayName"],
        "url": row["url"],
        "signingSecretSet": bool(row["signingSecret"]),
    }


def get_user_webhooks(db: sqlite3.Connection, user_id: int, *, include_secrets: bool = False) -> list[dict]:
    """Return webhooks in insertion order. Only trusted backend callers may request secrets."""
    rows = db.execute("""
        SELECT w.*, u.username FROM user_webhooks w JOIN users u ON u.id=w.owner
        WHERE w.owner=? ORDER BY w.rowid""", (user_id,))
    hooks = []
    for row in rows:
        hook = _webhook(row, row["username"])
        if include_secrets:
            hook["signingSecret"] = row["signingSecret"]
        hooks.append(hook)
    return hooks


@router.get(_HOOKS)
def list_user_webhooks(db: DB, user: Owner):
    return {"webhooks": get_user_webhooks(db, user["id"])}


def _webhook_body(body: dict) -> dict:
    body = body.copy()
    for alias, name in (("display_name", "displayName"), ("signing_secret", "signingSecret")):
        if alias in body:
            if name in body:
                raise HTTPException(400, f"duplicate field: {name}")
            body[name] = body.pop(alias)
    return body


@router.post(_HOOKS)
def create_user_webhook(db: DB, user: Owner, body: Payload):
    body = _webhook_body(body)
    url = _webhook_url(_string(body, "url"))
    secret = _secret(_string(body, "signingSecret"))
    if not secret:
        secret = "whsec_" + base64.b64encode(secrets.token_bytes(32)).decode("ascii")
    with db:
        row = db.execute("""
            INSERT INTO user_webhooks(id, owner, displayName, url, signingSecret)
            VALUES(?,?,?,?,?) RETURNING *""",
            (secrets.token_hex(8), user["id"], _string(body, "displayName"), url, secret),
        ).fetchone()
    return _webhook(row, user["username"])


def _get_webhook(db, owner: int, webhook_id: str):
    row = db.execute("SELECT * FROM user_webhooks WHERE owner=? AND id=?", (owner, webhook_id)).fetchone()
    return _not_found_if_missing(row, "webhook")


@router.get(_HOOKS + "/{webhook_id}:getSigningSecret")
def get_user_webhook_signing_secret(webhook_id: str, db: DB, user: Owner):
    row = _get_webhook(db, user["id"], webhook_id)
    return {"signingSecret": row["signingSecret"]}


@router.patch(_HOOKS + "/{webhook_id}")
def update_user_webhook(webhook_id: str, request: Request, db: DB, user: Owner, body: Payload):
    row = _get_webhook(db, user["id"], webhook_id)
    body = _webhook_body(body)
    fields = _mask(request, body)
    # Unsupported paths are ignored for webhooks. A masked empty secret clears it;
    # an empty URL never replaces a configured URL.
    url = name = secret = None
    if "url" in fields and _string(body, "url"):
        url = _webhook_url(body["url"])
    if "displayName" in fields or "display_name" in fields:
        name = _string(body, "displayName")
    if "signingSecret" in fields or "signing_secret" in fields:
        secret = _secret(_string(body, "signingSecret"))
    if url is not None or name is not None or secret is not None:
        with db:
            row = db.execute("""
                UPDATE user_webhooks SET url=coalesce(?,url), displayName=coalesce(?,displayName),
                    signingSecret=coalesce(?,signingSecret)
                WHERE owner=? AND id=? RETURNING *""", (url, name, secret, user["id"], webhook_id),
            ).fetchone()
            _not_found_if_missing(row, "webhook")
    return _webhook(row, user["username"])


@router.delete(_HOOKS + "/{webhook_id}")
def delete_user_webhook(webhook_id: str, db: DB, user: Owner):
    with db:
        if not db.execute("DELETE FROM user_webhooks WHERE owner=? AND id=?", (user["id"], webhook_id)).rowcount:
            raise HTTPException(404, "webhook not found")
    return {}


@router.patch(_VIEWS + "/{view_id}")
def update_view(view_id: str, request: Request, db: DB, user: Owner, body: Payload):
    changes = _view_fields(body, _mask(request, body))
    with _transaction(db):
        columns = ", ".join(f"{key}=?" for key in changes)
        db.execute(f"UPDATE memo_views SET {columns} WHERE owner=? AND id=?",
                   (*changes.values(), user["id"], view_id))
        return get_memo_view(view_id, db, user)


@router.delete(_VIEWS + "/{view_id}")
def delete_view(view_id: str, db: DB, user: Owner):
    with _transaction(db):
        if not db.execute("DELETE FROM memo_views WHERE owner=? AND id=?",
                          (user["id"], view_id)).rowcount:
            raise HTTPException(404, "memo view not found")
    return {}
