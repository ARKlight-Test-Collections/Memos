"""SpaceService and the user's private ordering of their spaces."""

import base64
import json
import re
import sqlite3
from contextlib import contextmanager
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Body, Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from .auth import current
from .database import connection
from .markdown import _EMOJI


def init(db: sqlite3.Connection) -> None:
    """Only accepted relationships live in space_members, including for memo queries."""
    db.execute("""
        CREATE TABLE IF NOT EXISTS spaces (
            uid TEXT PRIMARY KEY NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            icon TEXT
        )""")
    db.execute("""
        CREATE TABLE IF NOT EXISTS space_members (
            space TEXT NOT NULL REFERENCES spaces(uid) ON DELETE CASCADE,
            user INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
            role TEXT NOT NULL CHECK(role IN ('ADMIN', 'USER')),
            sortOrder INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(space, user)
        )""")
    db.execute("""
        CREATE TABLE IF NOT EXISTS space_invitations (
            space TEXT NOT NULL REFERENCES spaces(uid) ON DELETE CASCADE,
            user INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            role TEXT NOT NULL CHECK(role IN ('ADMIN', 'USER')),
            PRIMARY KEY(space, user)
        )""")
    db.execute("CREATE INDEX IF NOT EXISTS space_members_user ON space_members(user, space)")
    db.execute("CREATE INDEX IF NOT EXISTS space_invitations_user ON space_invitations(user, space)")


def role_for(db: sqlite3.Connection, space: str | None, user_id: int | None) -> str | None:
    """Return the active role for a bare space UID. Instance roles confer no membership."""
    if not space or user_id is None:
        return None
    row = db.execute("""
        SELECT m.role FROM space_members m
        JOIN spaces s ON s.uid=m.space JOIN users u ON u.id=m.user
        WHERE m.space=? AND m.user=? AND u.state='NORMAL' AND m.role IN ('ADMIN', 'USER')
    """, (space, user_id)).fetchone()
    return row["role"] if row else None


def is_last_admin(db: sqlite3.Connection, user_id: int, space: str | None = None) -> bool:
    """Also usable by account archival when called without a space in its write transaction."""
    return db.execute("""
        SELECT 1 FROM space_members m JOIN users u ON u.id=m.user
        WHERE m.user=? AND u.state='NORMAL' AND m.role='ADMIN'
          AND (? IS NULL OR m.space=?)
          AND NOT EXISTS (
            SELECT 1 FROM space_members other JOIN users ou ON ou.id=other.user
            WHERE other.space=m.space AND other.user<>m.user
              AND other.role='ADMIN' AND ou.state='NORMAL'
          )
        LIMIT 1
    """, (user_id, space, space)).fetchone() is not None


@contextmanager
def _transaction(db, *, write=True):
    # Acquire the SQLite write lock before checking membership, rank sets or last admins.
    # A caller with an existing transaction owns its commit.
    if not db.in_transaction:
        with db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield
        return
    db.execute("SAVEPOINT space_service")
    try:
        yield
    except BaseException:
        db.execute("ROLLBACK TO space_service")
        raise
    finally:
        db.execute("RELEASE space_service")


class _Error(HTTPException):
    def __init__(self, code, message):
        super().__init__({3: 400, 5: 404, 6: 409, 7: 403, 9: 400}[code], message)
        self.code = code


class _SpaceRoute(APIRoute):
    """Keep the REST gateway's error envelope and cache policy local to these routes."""

    def get_route_handler(self):
        handle = super().get_route_handler()

        async def route(request):
            try:
                response = await handle(request)
            except _Error as exc:
                response = JSONResponse(
                    {"code": exc.code, "message": exc.detail, "details": []}, exc.status_code
                )
            except RequestValidationError:
                response = JSONResponse({"code": 3, "message": "invalid request", "details": []}, 400)
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
            return response

        return route


router = APIRouter(route_class=_SpaceRoute)
DB = Annotated[sqlite3.Connection, Depends(connection)]
User = Annotated[dict, Depends(current)]
Payload = Annotated[dict | None, Body()]
_UID = re.compile(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,34}[a-zA-Z0-9])?")


def _query(request, name, proto_name, default=None):
    values = request.query_params.getlist(name) + request.query_params.getlist(proto_name)
    if len(values) > 1:
        raise _Error(3, f"duplicate parameter: {name}")
    return values[0] if values else default


# Memos encodes PageToken as a standard-base64 protobuf with int32 fields
# 1 (limit) and 2 (offset). A supplied token takes precedence over pageSize.
def _varint(n):
    result = bytearray()
    while n >= 128:
        result.append(128 | (n & 127))
        n >>= 7
    result.append(n)
    return result


def _token(limit, offset):
    raw = b"\x08" + _varint(limit) + b"\x10" + _varint(offset)
    return base64.b64encode(raw).decode("ascii")


def _read_varint(data):
    value = 0
    for shift in range(0, 64, 7):
        b = next(data)
        if shift == 63 and b > 1:
            raise ValueError
        value |= (b & 127) << shift
        if b < 128:
            return value
    raise ValueError


def _page(request):
    size = _query(request, "pageSize", "page_size", "0")
    token = _query(request, "pageToken", "page_token", "")
    if not re.fullmatch(r"[+-]?[0-9]{1,10}", size) or not -(2**31) <= int(size) < 2**31:
        raise _Error(3, "invalid page size")
    limit, offset = int(size), 0
    if token:
        try:
            data = iter(base64.b64decode(token, validate=True))
            fields = {}
            for tag in data:
                if tag not in (8, 16):
                    raise ValueError
                number = _read_varint(data) & 0xFFFFFFFF
                fields[tag] = number if number < 2**31 else number - 2**32
            limit, offset = fields.get(8, 0), fields.get(16, 0)
        except (ValueError, StopIteration):
            raise _Error(3, "invalid page token") from None
    return min(limit, 1000) if limit > 0 else 50, max(0, offset)


def _list(db, request, key, convert, sql, args):
    limit, offset = _page(request)
    rows = db.execute(sql + " LIMIT ? OFFSET ?", (*args, limit + 1, offset)).fetchall()
    return {
        key: [convert(row) for row in rows[:limit]],
        "nextPageToken": _token(limit, offset + limit) if len(rows) > limit else "",
    }


def _string(body, field):
    value = body.get(field)
    if value is None:
        return ""
    if not isinstance(value, str):
        raise _Error(3, f"{field} must be a string")
    return value


def _title(body):
    title = _string(body, "title").strip()
    if not title:
        raise _Error(3, "space title is required")
    return title


def _role(body, resource):
    value = body.get("role")
    if type(value) is int:
        value = {1: "ADMIN", 2: "USER"}.get(value)
    if value not in ("ADMIN", "USER"):
        raise _Error(3, f"space {resource} role must be ADMIN or USER")
    return value


def _mask(request, body):
    mask = _query(request, "updateMask", "update_mask")
    if mask is not None:
        return mask.split(",") if mask else []
    # grpc-gateway infers a nested path for an icon object, but plain icon for null.
    paths = []
    for key, value in body.items():
        if key == "icon" and isinstance(value, dict) and value:
            paths.extend("icon." + field for field in value)
        else:
            paths.append(key)
    return paths


def _icon(icon, path="icon"):
    if icon is not None and not isinstance(icon, dict):
        raise _Error(3, "space icon must specify emoji or lucide")
    if path != "icon" and not (icon or {}).get(path.split(".")[1]):
        raise _Error(3, f"{path} is in the update mask but not in the request")
    if icon is None:
        return None
    keys = [key for key in ("emoji", "lucide") if icon.get(key) is not None]
    if len(keys) != 1:
        raise _Error(3, "space icon must specify emoji or lucide")
    key = keys[0]
    value = _string(icon, key)
    if key == "emoji":
        if not _EMOJI.fullmatch(value):
            raise _Error(3, "icon must contain one fully qualified emoji")
    elif not 1 <= len(value.encode("utf-8")) <= 128:
        raise _Error(3, "icon name must contain 1 to 128 bytes")
    elif not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value):
        raise _Error(3, "icon name must use lowercase kebab-case")
    return json.dumps({key: value}, ensure_ascii=False)


def _require_member(db, uid, user):
    role = role_for(db, uid, user["id"])
    if not role:
        raise _Error(5, "space not found")
    return role


def _require_admin(role):
    if role != "ADMIN":
        raise _Error(7, "space administrator permission required")


def _require_active(db, user):
    if not db.execute("SELECT 1 FROM users WHERE id=? AND state='NORMAL'", (user["id"],)).fetchone():
        raise _Error(9, "space members must be active users")


_SPACE_SELECT = """
    SELECT s.*, m.role AS currentUserRole,
           (SELECT count(*) FROM space_members a JOIN users u ON u.id=a.user
            WHERE a.space=s.uid AND a.role IN ('ADMIN', 'USER') AND u.state='NORMAL') AS memberCount
    FROM spaces s JOIN space_members m ON m.space=s.uid
    JOIN users viewer ON viewer.id=m.user
    WHERE m.user=? AND viewer.state='NORMAL' AND m.role IN ('ADMIN', 'USER')
"""


def _space(row, *, metadata_only=False):
    result = {
        "name": "spaces/" + row["uid"],
        "title": row["title"],
        "description": row["description"],
        "currentUserRole": "ROLE_UNSPECIFIED" if metadata_only else row["currentUserRole"],
        "memberCount": 0 if metadata_only else row["memberCount"],
    }
    if row["icon"]:
        result["icon"] = json.loads(row["icon"])
    return result


def _summary(db, uid, user):
    row = db.execute(_SPACE_SELECT + " AND s.uid=?", (user["id"], uid)).fetchone()
    if not row:
        raise _Error(5, "space not found")
    return _space(row)


@router.get("/api/spaces")
def list_spaces(request: Request, db: DB, user: User):
    sql = _SPACE_SELECT + " ORDER BY m.sortOrder DESC, s.rowid DESC"
    return _list(db, request, "spaces", _space, sql, (user["id"],))


@router.get("/api/spaces/{uid}")
def get_space(uid: str, db: DB, user: User):
    return _summary(db, uid, user)


@router.post("/api/spaces")
def create_space(request: Request, db: DB, user: User, body: Payload = None):
    if body is None:
        raise _Error(3, "space is required")
    title = _title(body)
    uid = _query(request, "spaceId", "space_id", "").strip() or str(uuid4())
    if not _UID.fullmatch(uid):
        raise _Error(3, "invalid UID: must be 1-36 characters, contain only letters, digits, "
                        "or hyphens, and start and end with a letter or digit")
    description = _string(body, "description").strip()
    icon = _icon(body.get("icon"))
    with _transaction(db):
        _require_active(db, user)
        created = db.execute("""
            INSERT INTO spaces(uid, title, description, icon) VALUES (?,?,?,?)
            ON CONFLICT(uid) DO NOTHING
        """, (uid, title, description, icon))
        if not created.rowcount:
            raise _Error(6, "space already exists")
        db.execute("INSERT INTO space_members(space,user,role) VALUES (?,?,'ADMIN')",
                   (uid, user["id"]))
        return _summary(db, uid, user)


@router.patch("/api/spaces/{uid}")
def update_space(uid: str, request: Request, db: DB, user: User, body: Payload = None):
    body = body or {}
    paths = _mask(request, body)
    if not paths:
        raise _Error(3, "update mask is required")
    with _transaction(db):
        _require_admin(_require_member(db, uid, user))
        fields = {}
        for path in paths:
            if path == "title":
                fields["title"] = _title(body)
            elif path == "description":
                fields["description"] = _string(body, "description").strip()
            elif path in ("icon", "icon.emoji", "icon.lucide"):
                fields["icon"] = _icon(body.get("icon"), path)
            else:
                raise _Error(3, f"unsupported update mask path: {path}")
        updates = ", ".join(key + "=?" for key in fields)
        db.execute(f"UPDATE spaces SET {updates} WHERE uid=?", (*fields.values(), uid))
        return _summary(db, uid, user)
