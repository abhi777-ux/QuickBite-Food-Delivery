"""FR9: in-app notifications for every user role."""
import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from ..database import get_db
from ..deps import get_current_user

router = APIRouter(prefix="/api/notifications", tags=["FR9 Notifications"])


@router.get("")
def list_notifications(user: dict = Depends(get_current_user),
                       conn: sqlite3.Connection = Depends(get_db)):
    rows = conn.execute(
        "SELECT id, order_id, message, is_read, created_at FROM notifications "
        "WHERE user_id = ? ORDER BY id DESC LIMIT 50", (user["id"],)).fetchall()
    unread = conn.execute("SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = 0",
                          (user["id"],)).fetchone()[0]
    return {"unread": unread,
            "items": [dict(r) | {"is_read": bool(r["is_read"])} for r in rows]}


@router.post("/{notification_id}/read")
def mark_read(notification_id: int, user: dict = Depends(get_current_user),
              conn: sqlite3.Connection = Depends(get_db)):
    cur = conn.execute("UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?",
                       (notification_id, user["id"]))
    if cur.rowcount == 0:
        raise HTTPException(404, "Notification not found")
    conn.commit()
    return {"message": "Marked as read"}


@router.post("/read-all")
def mark_all_read(user: dict = Depends(get_current_user),
                  conn: sqlite3.Connection = Depends(get_db)):
    conn.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (user["id"],))
    conn.commit()
    return {"message": "All notifications marked as read"}
