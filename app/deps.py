"""Authentication dependencies: resolve the Bearer token to a user and enforce roles."""
import sqlite3

from fastapi import Depends, Header, HTTPException

from .database import get_db
from .security import token_hash


def get_current_user(authorization: str | None = Header(default=None),
                     conn: sqlite3.Connection = Depends(get_db)) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Please log in to continue")
    token = authorization.split(" ", 1)[1].strip()
    row = conn.execute(
        """SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id
           WHERE s.token_hash = ? AND s.expires_at > datetime('now','localtime')""",
        (token_hash(token),),
    ).fetchone()
    if row is None:
        raise HTTPException(401, "Session expired. Please log in again")
    if not row["is_active"]:
        raise HTTPException(403, "Your account has been deactivated by the admin")
    return dict(row)


def require_role(*roles: str):
    def checker(user: dict = Depends(get_current_user)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(403, "You are not allowed to do this")
        return user
    return checker
