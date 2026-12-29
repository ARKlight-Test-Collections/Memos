import secrets
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal

from backend import auth, database, filters, instance, markdown, spaces, userdata, users
from backend.auth import current
from backend.database import connection
from backend.calendar_view import calendar_model
from fastapi import Depends, FastAPI, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

root = Path(__file__).parent
app = FastAPI()
database.initialize(auth, users, spaces, userdata)
for module in (auth, instance, users, spaces, userdata):
    app.include_router(module.router)


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        bearer = request.headers.get("authorization", "").lower().startswith("bearer ")
        if origin != str(request.base_url).rstrip("/") and not (origin is None and bearer and not request.cookies):
            return JSONResponse({"detail": "Invalid origin"}, 403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


class NewMemo(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    content: str = Field(max_length=100000)


class CreateMemo(NewMemo):
    createTime: AwareDatetime | None = Field(default=None, strict=False)


class Changes(NewMemo):
    content: str = Field(default=None, max_length=100000)
    pinned: bool = None
    state: Literal["NORMAL", "ARCHIVED"] = None


def record(row, *, include_blocks=True):
    result = dict(row)
    result.pop("owner")
    result.update(name="memos/" + row["uid"], pinned=bool(row["pinned"]), visibility="PRIVATE")
    result.update((markdown.card_content if include_blocks else markdown.metadata)(result["content"]))
    result.setdefault("files", [])
    return result


def owned(db, uid, user):
    row = db.execute("SELECT * FROM memos WHERE uid=? AND owner=?", (uid, user["id"])).fetchone()
    if not row:
        raise HTTPException(404, "Memo not found")
    result = record(row)
    result["files"] = [dict(f) for f in db.execute("SELECT id,filename FROM files WHERE memo=?", (uid,))]
    return result


@app.get("/api/memos")
def feed(state: Literal["NORMAL", "ARCHIVED"]="NORMAL", cursor: str | None=None,
         limit: int=20, filter: str = "", db=Depends(connection), user=Depends(current)):
    if not 1 <= limit <= 200:
        raise HTTPException(422, "Invalid limit")
    args = [user["id"], state]
    query = "SELECT * FROM memos WHERE owner=? AND state=?"
    if cursor:
        last = owned(db, cursor, user)
        if last["state"] != state:
            raise HTTPException(409, "Refresh the list")
        query += " AND (pinned,createTime,uid)<(?,?,?)"
        args.extend([last["pinned"], last["createTime"], cursor])
    sql = query + " ORDER BY pinned DESC,createTime DESC,uid DESC"
    if filter:
        try:
            match = filters.compile_filter(filter)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        if match.space_names:
            raise HTTPException(400, "Space filters require a space timeline")
        rows = []
        for row in db.execute(sql, args):
            memo = record(row, include_blocks=False)
            files = db.execute("SELECT filename FROM files WHERE memo=?", (row["uid"],)).fetchall()
            if match(dict(memo, creator=user["username"], creatorId=user["id"],
                          attachments=[dict(f) for f in files])):
                rows.append(row)
                if len(rows) > limit:
                    break
    else:
        rows = db.execute(sql+" LIMIT ?", (*args, limit+1)).fetchall()
    items = {r["uid"]: record(r) for r in rows[:limit]}
    if items:
        marks = ",".join("?" for _ in items)
        for f in db.execute(f"SELECT memo,id,filename FROM files WHERE memo IN ({marks})", tuple(items)):
            items[f["memo"]]["files"].append({"id": f["id"], "filename": f["filename"]})
    return {"items": list(items.values()), "nextCursor": rows[limit-1]["uid"] if len(rows)>limit else None}


def now():
    return datetime.now(timezone.utc).isoformat()


@app.post("/api/memos", status_code=201)
def create(body: CreateMemo, db=Depends(connection), user=Depends(current)):
    if not body.content.strip():
        raise HTTPException(422, "Empty memo")
    uid, stamp = secrets.token_urlsafe(12), now()
    created = body.createTime.astimezone(timezone.utc).isoformat() if body.createTime else stamp
    with db:
        db.execute("INSERT INTO memos(uid,owner,content,createTime,updateTime) VALUES (?,?,?,?,?)",
                   (uid, user["id"], body.content, created, stamp))
        return owned(db, uid, user)


@app.post("/api/preview")
def preview(body: NewMemo, user=Depends(current)):
    return {"html": markdown.render(body.content), **markdown.metadata(body.content)}


class TaskChange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    checked: bool
    index: int | None = Field(default=None, ge=0)


@app.patch("/api/memos/{uid}/tasks")
def change_tasks(uid: str, body: TaskChange, request: Request, db=Depends(connection), user=Depends(current)):
    with db:
        memo = check(db, uid, request, user)
        if memo["state"] != "NORMAL":
            raise HTTPException(409, "Restore first")
        try:
            if body.index is None:
                content = markdown.set_all_tasks(memo["content"], body.checked)
            else:
                content = markdown.toggle_task(memo["content"], body.index, body.checked)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        if content != memo["content"]:
            db.execute("""UPDATE memos SET content=?,updateTime=?,revision=revision+1
                          WHERE uid=? AND owner=?""", (content, now(), uid, user["id"]))
        return owned(db, uid, user)


@app.get("/api/memos/{uid}")
def detail(uid: str, db=Depends(connection), user=Depends(current)):
    return owned(db, uid, user)


def check(db, uid, request, user):
    db.execute("BEGIN IMMEDIATE")
    memo = owned(db, uid, user)
    revision = request.headers.get("if-match")
    if not revision:
        raise HTTPException(428, "Missing revision")
    if revision != f'"{memo["revision"]}"':
        raise HTTPException(409, "Memo changed. Copy your draft and reload.")
    return memo


@app.patch("/api/memos/{uid}")
def update(uid: str, body: Changes, request: Request, db=Depends(connection), user=Depends(current)):
    changes = body.model_dump(exclude_unset=True)
    if not changes or not changes.get("content", "ok").strip():
        raise HTTPException(422, "Empty update")
    with db:
        memo = check(db, uid, request, user)
        if memo["state"] == "ARCHIVED" and changes != {"state": "NORMAL"}:
            raise HTTPException(409, "Restore first")
        if changes.keys() == {"pinned"}:
            # Changing the owner's timeline order is not a content edit.
            db.execute("""UPDATE memos SET pinned=?, revision=revision+1
                          WHERE uid=? AND owner=?""", (changes["pinned"], uid, user["id"]))
            return owned(db, uid, user)
        memo.update(changes)
        db.execute("""UPDATE memos SET content=?,state=?,pinned=?,updateTime=?,revision=revision+1
                      WHERE uid=? AND owner=?""",
                   (memo["content"], memo["state"], memo["pinned"], now(), uid, user["id"]))
        return owned(db, uid, user)


@app.delete("/api/memos/{uid}", status_code=204)
def delete(uid: str, request: Request, db=Depends(connection), user=Depends(current)):
    with db:
        check(db, uid, request, user)
        db.execute("DELETE FROM memos WHERE uid=? AND owner=?", (uid, user["id"]))


@app.post("/api/memos/{uid}/files")
def attach(uid: str, file: UploadFile, request: Request, db=Depends(connection), user=Depends(current)):
    data = file.file.read(10485761)
    if len(data) > 10485760:
        raise HTTPException(413, "Maximum attachment size is 10 MiB")
    with db:
        if check(db, uid, request, user)["state"] != "NORMAL":
            raise HTTPException(409, "Restore first")
        db.execute("INSERT INTO files VALUES (?,?,?,?)",
                   (secrets.token_urlsafe(16), uid, file.filename, data))
        db.execute("UPDATE memos SET revision=revision+1,updateTime=? WHERE uid=? AND owner=?",
                   (now(), uid, user["id"]))
        return owned(db, uid, user)


class Location(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


LOCATIONS = """CREATE TABLE IF NOT EXISTS locations(
    memo TEXT PRIMARY KEY REFERENCES memos(uid) ON DELETE CASCADE, latitude REAL, longitude REAL)"""


@app.put("/api/locations/{uid}", status_code=204)
def set_location(uid: str, body: Location, db=Depends(connection), user=Depends(current)):
    with db:
        db.execute(LOCATIONS)
        if not db.execute("SELECT 1 FROM memos WHERE uid=? AND owner=?", (uid, user["id"])).fetchone():
            raise HTTPException(404, "Memo not found")
        db.execute("INSERT OR REPLACE INTO locations VALUES (?,?,?)", (uid, body.latitude, body.longitude))


@app.get("/api/locations")
def locations(db=Depends(connection), user=Depends(current)):
    db.execute(LOCATIONS)
    rows = db.execute("""SELECT uid,content,latitude,longitude FROM locations
                         JOIN memos ON memo=uid WHERE owner=?""", (user["id"],))
    return {"locations": [dict(row) for row in rows]}


def library_entry(row):
    """Classify for display only; downloads still use the owner-checked file route."""
    extension = row["filename"].rpartition(".")[2].lower() if "." in row["filename"] else ""
    previewable = extension in {"png", "jpg", "jpeg", "gif", "webp"}
    if previewable or extension in {"svg", "mp4", "webm", "mov"}:
        kind = "Media"
    elif extension in {"mp3", "wav", "ogg", "m4a", "flac"}:
        kind = "Audio"
    else:
        kind = "Documents"
    return dict(row, kind=kind, previewable=previewable)


@app.get("/api/attachments")
def attachment_library(db=Depends(connection), user=Depends(current)):
    rows = db.execute("""SELECT id,filename,memo,createTime,length(data) AS size FROM files
                         JOIN memos ON memo=uid WHERE owner=? ORDER BY createTime DESC""", (user["id"],))
    return {"attachments": [library_entry(row) for row in rows]}


@app.get("/api/files/{fid}")
def download(fid: str, db=Depends(connection), user=Depends(current)):
    row = db.execute("""SELECT data FROM files JOIN memos ON memo=uid
                        WHERE id=? AND owner=?""", (fid, user["id"])).fetchone()
    if not row:
        raise HTTPException(404, "File not found")
    return Response(row["data"], media_type="application/octet-stream",
                    headers={"Content-Disposition": "attachment"})


@app.get("/api/calendar")
def calendar_period(today: date, period: str = "", origin: str = "", user=Depends(current)):
    return calendar_model(period, today, origin=origin)


@app.get("/calendar")
@app.get("/calendar/{period:path}")
@app.get("/memos/{uid}")
@app.get("/archived")
@app.get("/views")
@app.get("/attachments")
@app.get("/map")
def notebook():
    return FileResponse(root / "build/index.html")


# Serve the compiled ARKlight shell and its matching scripts as one build.
app.mount("/memos", StaticFiles(directory=root / "build"))
app.mount("/", StaticFiles(directory=root / "build", html=True))
