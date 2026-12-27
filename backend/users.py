"""Username-based UserService resources. Ownership is always stored by ID."""

import re
import sqlite3
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request

from . import auth, instance
from .auth import body, current, fields, optional_user, string, timestamp, user_resource
from .database import connection

router = APIRouter()
USERNAME = re.compile(r"[a-zA-Z0-9]([a-zA-Z0-9-]{0,34}[a-zA-Z0-9])?")
ORDER = " ORDER BY createTime DESC, state DESC, id DESC"


def init(db):
    db.execute("""CREATE TABLE IF NOT EXISTS user_settings(
        owner INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        key TEXT NOT NULL, value TEXT NOT NULL, PRIMARY KEY(owner,key))""")
    db.execute("""CREATE TABLE IF NOT EXISTS linked_identities(
        owner INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        provider TEXT NOT NULL REFERENCES identity_providers(uid) ON DELETE CASCADE,
        subject TEXT NOT NULL, PRIMARY KEY(owner,provider), UNIQUE(provider,subject))""")
    db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS users_email_nonempty
                  ON users(lower(trim(email))) WHERE trim(email)<>''""")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_login ON users(username COLLATE NOCASE)")


def _lookup(db, username, *, missing=404):
    user = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    if not user:
        raise HTTPException(missing, "user not found")
    return user


def _target(db, username, viewer, *, admin=False):
    user = _lookup(db, username, missing=400)
    if user["id"] != viewer["id"] and not (admin and viewer["role"] == "ADMIN"):
        raise HTTPException(403, "permission denied")
    return user


def create_account(db, request, data, viewer, legacy=False):
    username = string(data, "username")
    password = string(data, "password")
    if not legacy and not USERNAME.fullmatch(username):
        raise HTTPException(400, "Invalid username")
    if not 8 <= len(password) <= 256:
        raise HTTPException(400, "Password must have 8 to 256 characters")
    config = instance.setting(db, "GENERAL")
    if config["disallowPasswordAuth"]:
        raise HTTPException(403, "Password registration is disabled")
    admin = viewer and viewer["role"] == "ADMIN"
    if viewer and not admin:
        raise HTTPException(403, "Only administrators may create other users")
    if not admin:
        auth.charge(db, request, "signup", username)
    digest = auth.hasher.hash(password)
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            first = db.execute("SELECT 1 FROM users LIMIT 1").fetchone() is None
            if not first and not admin and config["disallowUserRegistration"]:
                raise HTTPException(403, "Registration is disabled")
            role = "ADMIN" if first or (admin and data.get("role") == "ADMIN") else "USER"
            stamp = timestamp()
            cursor = db.execute("""INSERT INTO users
                (uid, username, password, role, displayName, email, createTime, updateTime)
                VALUES (?,?,?,?,?,?,?,?)""", (str(uuid.uuid4()), username, digest, role,
                string(data,"displayName") or username, string(data,"email").strip(), stamp, stamp))
            return db.execute("SELECT * FROM users WHERE id=?", (cursor.lastrowid,)).fetchone()
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Username or email already in use") from None


@router.post("/api/users")
def register(request: Request, data=Depends(body), db=Depends(connection), viewer=Depends(optional_user)):
    user = create_account(db, request, data, viewer)
    return user_resource(user, user)


@router.get("/api/users")
def list_users(db=Depends(connection), viewer=Depends(auth.admin)):
    return {"users": [user_resource(row, viewer) for row in db.execute("SELECT * FROM users" + ORDER)]}


@router.get("/api/users/{username}")
def get_user(username: str, db=Depends(connection), viewer=Depends(current)):
    return user_resource(_lookup(db, username), viewer)


@router.patch("/api/users/{username}")
def update_user(username: str, request: Request, data=Depends(body), db=Depends(connection), viewer=Depends(current)):
    user = _target(db, username, viewer, admin=True)
    changes = {}
    for field in auth.update_mask(request, data):
        if field not in ("displayName", "description", "email", "password"):
            raise HTTPException(400, "Unsupported profile field")
        value = string(data, field)
        if field == "password":
            if not 8 <= len(value) <= 256:
                raise HTTPException(400, "Invalid password length")
            value = auth.hasher.hash(value)
        changes[field] = value
    changes["updateTime"] = timestamp()
    try:
        with db:
            columns = ", ".join(f"{key}=?" for key in changes)
            db.execute(f"UPDATE users SET {columns} WHERE id=?", (*changes.values(), user["id"]))
            if "password" in changes:
                auth.revoke_sessions(db, user["id"])
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Email already in use") from None
    return user_resource(_lookup(db, username), viewer)
