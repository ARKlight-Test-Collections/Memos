"""Session, bearer and personal-token authentication for the Memos API."""

import base64
import hashlib
import hmac
import json
import re
import secrets
import time
import uuid
from datetime import datetime, timezone
from urllib.parse import quote

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse

from .database import connection

router = APIRouter()
hasher = PasswordHasher()
SESSION = "memos_session"
REFRESH = "memos_refresh"
PAT_PREFIX = "memos_pat_"
SESSION_TTL = 7 * 86400
REFRESH_TTL = 30 * 86400
ACCESS_TTL = 15 * 60


def init(db):
    db.execute("""CREATE TABLE IF NOT EXISTS auth_keys(
        id INTEGER PRIMARY KEY CHECK(id=1), secret BLOB NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS personal_access_tokens(
        id TEXT PRIMARY KEY, owner INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        digest TEXT UNIQUE NOT NULL, description TEXT NOT NULL, createTime TEXT NOT NULL,
        expires INTEGER, lastUseTime TEXT)""")
    db.execute("""CREATE INDEX IF NOT EXISTS personal_token_owner
                  ON personal_access_tokens(owner)""")
    db.execute("""CREATE TABLE IF NOT EXISTS auth_attempts(
        scope TEXT, subject TEXT, expires INTEGER NOT NULL, attempts INTEGER NOT NULL,
        PRIMARY KEY(scope, subject))""")
    db.execute("CREATE INDEX IF NOT EXISTS auth_expiry ON auth_attempts(expires)")
    db.execute("CREATE INDEX IF NOT EXISTS session_owner ON sessions(owner)")


def timestamp(seconds=None):
    stamp = datetime.now(timezone.utc) if seconds is None else datetime.fromtimestamp(seconds, timezone.utc)
    return stamp.isoformat().replace("+00:00", "Z")


def user_resource(user, viewer):
    """Only the account and admins may see its email. Never serialize credentials."""
    result = {key: user[key] or "" for key in (
        "username", "displayName", "description", "avatarUrl", "role", "state", "createTime", "updateTime"
    )}
    result["name"] = "users/" + user["username"]
    if viewer and (viewer["id"] == user["id"] or viewer["role"] == "ADMIN"):
        result["email"] = user["email"] or ""
    if result["avatarUrl"].startswith("data:"):
        result["avatarUrl"] = "/file/users/" + quote(user["username"], safe="") + "/avatar"
    return result


def _b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


# Only this fixed header is accepted. The key is local to the database and
# created on first issuance, inside the session write transaction.
_HEADER = _b64(b'{"alg":"HS256","kid":"v1","typ":"JWT"}')


def _sign(secret, claims):
    payload = _b64(json.dumps(claims, separators=(",", ":")).encode())
    message = f"{_HEADER}.{payload}"
    return message + "." + _b64(hmac.digest(secret, message.encode(), "sha256"))


def _password_binding(secret, user):
    value = f"memos.access-token.auth-hash\0{user['id']}\0{user['password']}"
    return hmac.digest(secret, value.encode(), "sha256").hex()


def _claims(db, token, kind):
    if not token or len(token) > 4096 or not token.isascii() or token.count(".") != 2:
        return None
    header, data, signature = token.split(".")
    if header != _HEADER:
        return None
    key = db.execute("SELECT secret FROM auth_keys WHERE id=1").fetchone()
    if not key:
        return None
    secret = key["secret"]
    expected = hmac.digest(secret, f"{header}.{data}".encode(), "sha256")
    if not hmac.compare_digest(signature, _b64(expected)):
        return None
    # Only signed, server-issued data is decoded.
    claims = json.loads(base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)))
    if (claims["iss"] != "memos" or claims["type"] != kind
            or claims["aud"] != [f"user.{kind}-token"] or claims["exp"] <= time.time()):
        return None
    return claims, secret


def _access_user(db, token):
    checked = _claims(db, token, "access")
    if not checked:
        return None
    claims, secret = checked
    user = db.execute("SELECT * FROM users WHERE id=? AND state='NORMAL'", (claims["sub"],)).fetchone()
    if user and hmac.compare_digest(claims["auth_hash"], _password_binding(secret, user)):
        return user
    return None


def token_digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _pat_user(db, token):
    digest = token_digest(token)
    user = db.execute("""SELECT u.* FROM users u JOIN personal_access_tokens t ON t.owner=u.id
        WHERE t.digest=? AND u.state='NORMAL' AND (t.expires IS NULL OR t.expires>unixepoch())""",
                      (digest,)).fetchone()
    if user:
        # Authentication can also be called inside an existing transaction.
        nested = db.in_transaction
        db.execute("UPDATE personal_access_tokens SET lastUseTime=? WHERE digest=?", (timestamp(), digest))
        if not nested:
            db.commit()
    return user


def _session_token(request):
    # Old sessions were raw token_urlsafe strings; the prefix used for refresh
    # rows must never be accepted as a legacy session cookie.
    token = request.cookies.get(SESSION, "")
    return token if re.fullmatch(r"[A-Za-z0-9_-]+", token) else None


def _session_user(db, token):
    return db.execute("""SELECT u.* FROM users u JOIN sessions s ON s.owner=u.id
        WHERE s.token=? AND s.expires>unixepoch() AND u.state='NORMAL'""", (token,)).fetchone()


def _refresh_id(request, db):
    checked = _claims(db, request.cookies.get(REFRESH), "refresh")
    return "refresh:" + checked[0]["tid"] if checked else None


def optional_user(request: Request, db=Depends(connection)) -> dict | None:
    """Resolve one explicit bearer credential or the legacy ARKlight cookie."""
    header = request.headers.get("authorization")
    if header is not None:
        scheme, _, token = header.partition(" ")
        if scheme.lower() != "bearer" or not token:
            return None
        user = _pat_user(db, token) if token.startswith(PAT_PREFIX) else _access_user(db, token)
    else:
        user = _session_user(db, _session_token(request))
    if user is None:
        return None
    if request.headers.get("x-account", str(user["id"])) != str(user["id"]):
        raise HTTPException(409, "Account changed. Reload this tab.")
    return {key: user[key] for key in user.keys() if key != "password"}


def current(request: Request, db=Depends(connection)) -> dict:
    user = optional_user(request, db)
    if user is None:
        raise HTTPException(401, "Sign in to continue")
    return user


def admin(user=Depends(current)):
    if user["role"] != "ADMIN":
        raise HTTPException(403, "permission denied")
    return user


def file_user(request, db):
    """File requests from browser image elements can also use a refresh cookie."""
    user = optional_user(request, db)
    if user is not None or "authorization" in request.headers:
        return user
    row = _session_user(db, _refresh_id(request, db))
    return {key: row[key] for key in row.keys() if key != "password"} if row else None


def _secure(request):
    return (request.url.scheme == "https"
            or "https" in (p.strip().lower() for p in request.headers.get("x-forwarded-proto", "").split(","))
            or "proto=https" in request.headers.get("forwarded", "").lower()
            or request.headers.get("origin", "").lower().startswith("https://"))


def _cookie(request, response, name, token, seconds):
    response.set_cookie(name, token, max_age=seconds, httponly=True, secure=_secure(request),
                        expires=seconds, samesite="lax", path="/")


def clear_cookies(request, response):
    for name in (REFRESH, SESSION):
        response.delete_cookie(name, secure=_secure(request), httponly=True, samesite="lax")


def revoke_sessions(db, owner, keep_request=None):
    """Password changes leave at most the browser making the change signed in."""
    keep = None
    if keep_request is not None:
        if "authorization" in keep_request.headers:
            keep = _refresh_id(keep_request, db)
        else:
            keep = _session_token(keep_request)
    db.execute("DELETE FROM sessions WHERE owner=? AND token IS NOT ?", (owner, keep))


def _issue(db, request, response, user):
    now = int(time.time())
    db.execute("INSERT OR IGNORE INTO auth_keys VALUES(1,?)", (secrets.token_bytes(32),))
    secret = db.execute("SELECT secret FROM auth_keys WHERE id=1").fetchone()["secret"]
    tid = str(uuid.uuid4())
    common = {"iss": "memos", "iat": now, "sub": str(user["id"])}
    refresh = _sign(secret, dict(common, aud=["user.refresh-token"], type="refresh",
                                 tid=tid, exp=now + REFRESH_TTL))
    db.execute("DELETE FROM sessions WHERE expires<=?", (now,))
    db.execute("INSERT INTO sessions(token,owner,expires) VALUES(?,?,?)",
               ("refresh:" + tid, user["id"], now + REFRESH_TTL))
    _cookie(request, response, REFRESH, refresh, REFRESH_TTL)
    access = _sign(secret, dict(common, aud=["user.access-token"], type="access", exp=now + ACCESS_TTL,
                                role=user["role"], username=user["username"], status=user["state"],
                                auth_hash=_password_binding(secret, user)))
    return {"accessToken": access, "accessTokenExpireTime": timestamp(now + ACCESS_TTL)}


def charge(db, request, scope, username=""):
    """Reserve before verifying, across workers. Return handles for refund on success."""
    address = request.client.host if request.client else ""
    budgets = {"signin": (30, 900), "signup": (10, 3600), "validate": (60, 60)}
    limits = [(scope, address, *budgets[scope])]
    if username:
        limits.append(("account", token_digest(username.lower()), 10, 900))
    now = int(time.time())
    reserved = []
    with db:
        db.execute("DELETE FROM auth_attempts WHERE expires<=?", (now,))
        for name, key, maximum, window in limits:
            if not key:
                continue
            row = db.execute("""INSERT INTO auth_attempts VALUES(?,?,?,1)
                ON CONFLICT(scope,subject) DO UPDATE SET attempts=attempts+1
                RETURNING attempts,expires""", (name, key, now + window)).fetchone()
            if row["attempts"] > maximum:
                raise HTTPException(429, "too many attempts", headers={"Retry-After": str(row["expires"] - now)})
            reserved.append((name, key, row["expires"]))
    return reserved


def _refund(db, reserved):
    with db:
        db.executemany("""UPDATE auth_attempts SET attempts=attempts-1
            WHERE scope=? AND subject=? AND expires=?""", reserved)


def _password_user(db, request, username, password, legacy=False):
    from .instance import setting

    if setting(db, "GENERAL")["disallowPasswordAuth"]:
        raise HTTPException(403, "password sign-in is disabled")
    reserved = charge(db, request, "signin", username)
    row = db.execute("SELECT * FROM users WHERE username=? COLLATE NOCASE", (username,)).fetchone()
    try:
        matched = row and row["password"] and hasher.verify(row["password"], password)
    except (VerificationError, InvalidHashError):
        matched = False
    if not matched:
        if legacy:
            raise HTTPException(401, "Invalid username or password")
        raise HTTPException(400, "unmatched username and password")
    _refund(db, reserved)
    return row


def _active(db, row):
    # A concurrent password reset during verification must not mint a new session.
    fresh = db.execute("SELECT * FROM users WHERE id=? AND password=?",
                       (row["id"], row["password"])).fetchone()
    if not fresh:
        raise HTTPException(401, "invalid credentials")
    if fresh["state"] != "NORMAL":
        raise HTTPException(403, "user has been archived")
    return fresh


def camel(key):
    return re.sub(r"_([a-z])", lambda m: m[1].upper(), key)


def fields(value, label="request body"):
    """Accept both protobuf JSON and proto field names, never transform map keys."""
    if not isinstance(value, dict):
        raise HTTPException(400, f"{label} must be an object")
    result = {camel(key): item for key, item in value.items() if item is not None}
    if len(result) != sum(item is not None for item in value.values()):
        raise HTTPException(400, f"duplicate field in {label}")
    return result


def body(value=Body(None)):
    return fields({} if value is None else value)


def string(data, name):
    value = data.get(name, "")
    if not isinstance(value, str):
        raise HTTPException(400, f"{name} must be a string")
    return value


def update_mask(request, data):
    query = request.query_params
    explicit = query.get("updateMask", query.get("update_mask", data.get("updateMask")))
    if explicit is None:
        paths = [key for key in data if key != "name"]
    elif isinstance(explicit, str) and explicit:
        paths = [camel(key) for key in explicit.split(",")]
    else:
        paths = []
    if not paths or not all(paths):
        raise HTTPException(400, "update mask is empty")
    return paths


@router.post("/api/auth/signin")
def signin(request: Request, response: Response, db=Depends(connection), data=Depends(body)):
    if ("passwordCredentials" in data) == ("ssoCredentials" in data):
        raise HTTPException(400, "invalid credentials")
    if "passwordCredentials" in data:
        creds = fields(data["passwordCredentials"])
        row = _password_user(db, request, string(creds, "username"), string(creds, "password"))
    else:
        raise HTTPException(501, "SSO is not configured")
    with db:
        db.execute("BEGIN IMMEDIATE")
        user = _active(db, row)
        # Do not let a legacy cookie silently select a different account.
        if SESSION in request.cookies:
            db.execute("DELETE FROM sessions WHERE token=?", (_session_token(request),))
            response.delete_cookie(SESSION)
        return {"user": user_resource(user, user), **_issue(db, request, response, user)}


@router.post("/api/auth/refresh")
def refresh(request: Request, response: Response, db=Depends(connection)):
    with db:
        db.execute("BEGIN IMMEDIATE")
        token = _refresh_id(request, db)
        row = _session_user(db, token)
        if not row:
            raise HTTPException(401, "invalid refresh token")
        db.execute("DELETE FROM sessions WHERE token=?", (token,))
        return _issue(db, request, response, row)


@router.get("/api/auth/me")
def me(request: Request, user=Depends(optional_user)):
    if user is None:
        response = JSONResponse({"detail": "user not found"}, status_code=401)
        response.delete_cookie(REFRESH, secure=_secure(request), httponly=True)
        return response
    return {"user": user_resource(user, user)}


@router.post("/api/auth/signout")
def signout(request: Request, response: Response, user=Depends(current), db=Depends(connection)):
    with db:
        db.execute("DELETE FROM sessions WHERE owner=? AND token IN (?,?)",
                   (user["id"], _refresh_id(request, db), _session_token(request)))
    clear_cookies(request, response)
    return {}


@router.post("/api/session")
@router.post("/api/signup")
def legacy_login(request: Request, response: Response, data=Depends(body), db=Depends(connection)):
    from .users import create_account

    username, password = string(data, "username"), string(data, "password")
    if request.url.path.endswith("/signup"):
        if not re.fullmatch(r"[a-zA-Z0-9_.-]{3,40}", username) or not 8 <= len(password) <= 256:
            raise HTTPException(422, "Invalid username or password")
        row = create_account(db, request, {"username": username, "password": password},
                             viewer=None, legacy=True)
    else:
        row = _password_user(db, request, username, password, legacy=True)
    with db:
        db.execute("BEGIN IMMEDIATE")
        user = _active(db, row)
        token = secrets.token_urlsafe(32)
        db.execute("DELETE FROM sessions WHERE expires<=unixepoch() OR token IN (?,?)",
                   (_session_token(request), _refresh_id(request, db)))
        db.execute("INSERT INTO sessions(token,owner,expires) VALUES(?,?,unixepoch()+?)",
                   (token, user["id"], SESSION_TTL))
    if REFRESH in request.cookies:
        response.delete_cookie(REFRESH)
    _cookie(request, response, SESSION, token, SESSION_TTL)
    return {"id": user["id"], "username": user["username"]}


@router.get("/api/session")
def legacy_session(user=Depends(current)):
    return {"id": user["id"], "username": user["username"]}


@router.delete("/api/session", status_code=204)
def legacy_logout(request: Request, response: Response, db=Depends(connection)):
    with db:
        db.execute("DELETE FROM sessions WHERE token=?", (_session_token(request),))
    response.delete_cookie(SESSION, secure=_secure(request), httponly=True)
