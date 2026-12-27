"""SQLite schema shared by the FastAPI routers."""
import os
import sqlite3
from contextlib import closing
from pathlib import Path

database = os.getenv("MEMOS_DB", Path(__file__).resolve().parents[1] / "memos.sqlite")


def connect():
    db = sqlite3.connect(database, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


def connection():
    with closing(connect()) as db:
        yield db


def initialize(*modules):
    with closing(connect()) as db, db:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version > 2:
            raise RuntimeError("Unsupported notebook schema")
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("BEGIN IMMEDIATE")
        if version == 0:
            db.execute("""CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY, username TEXT UNIQUE COLLATE NOCASE, password TEXT)""")
            db.execute("""CREATE TABLE IF NOT EXISTS sessions(
        token TEXT PRIMARY KEY, owner INTEGER REFERENCES users, expires INTEGER)""")
            db.execute("""CREATE TABLE IF NOT EXISTS memos(
        uid TEXT PRIMARY KEY, owner INTEGER REFERENCES users, content TEXT,
        state TEXT DEFAULT 'NORMAL', pinned INTEGER DEFAULT 0,
        createTime TEXT, updateTime TEXT, revision INTEGER DEFAULT 1)""")
            db.execute("""CREATE INDEX IF NOT EXISTS feed ON memos(owner,state,pinned DESC,createTime DESC,uid DESC)""")
            db.execute("""CREATE TABLE IF NOT EXISTS files(
        id TEXT PRIMARY KEY, memo TEXT REFERENCES memos(uid) ON DELETE CASCADE,
        filename TEXT, data BLOB)""")
        if version < 2:
            for field in ("uid TEXT", "role TEXT DEFAULT 'USER'", "state TEXT DEFAULT 'NORMAL'",
                          "displayName TEXT DEFAULT ''", "email TEXT DEFAULT ''", "avatarUrl TEXT DEFAULT ''",
                          "description TEXT DEFAULT ''", "createTime TEXT", "updateTime TEXT"):
                db.execute("ALTER TABLE users ADD COLUMN " + field)
            db.execute("""UPDATE users SET uid=lower(hex(randomblob(16))), displayName=username,
                          createTime=strftime('%Y-%m-%dT%H:%M:%SZ','now'),
                          updateTime=strftime('%Y-%m-%dT%H:%M:%SZ','now')""")
            db.execute("CREATE UNIQUE INDEX users_uid ON users(uid)")
        for module in modules:
            module.init(db)
        db.execute("PRAGMA user_version=2")
