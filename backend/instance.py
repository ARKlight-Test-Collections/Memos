"""Public bootstrap metadata and account registration policy."""
from fastapi import APIRouter, Depends
from . import auth
from .database import connection

router = APIRouter()


def setting(db, key):
    if key != "GENERAL":
        raise ValueError("Unknown settings group")
    return {"disallowPasswordAuth": False, "disallowUserRegistration": False}


@router.get("/api/instance/profile")
def profile(db=Depends(connection), user=Depends(auth.optional_user)):
    result = {"needsSetup": not db.execute("SELECT 1 FROM users LIMIT 1").fetchone()}
    if user:
        row = db.execute("SELECT * FROM users WHERE role='ADMIN' ORDER BY id LIMIT 1").fetchone()
        if row:
            result["admin"] = auth.user_resource(row, user)
    return result


@router.get("/api/instance/settings/GENERAL")
def general(db=Depends(connection)):
    return {"name": "instance/settings/GENERAL", "generalSetting": setting(db, "GENERAL")}
