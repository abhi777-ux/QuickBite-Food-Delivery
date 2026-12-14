"""FR10: admin manages users, restaurants and complaints."""
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Query

from ..database import get_db
from ..deps import require_role
from ..schemas import ActiveIn, ComplaintResolveIn
from ..services import notify

router = APIRouter(prefix="/api/admin", tags=["FR10 Admin"])
admin = require_role("admin")


@router.get("/stats")
def stats(user: dict = Depends(admin), conn: sqlite3.Connection = Depends(get_db)):
    one = lambda sql: conn.execute(sql).fetchone()[0]  # noqa: E731
    return {
        "users": one("SELECT COUNT(*) FROM users"),
        "customers": one("SELECT COUNT(*) FROM users WHERE role='customer'"),
        "restaurants": one("SELECT COUNT(*) FROM restaurants"),
        "delivery_partners": one("SELECT COUNT(*) FROM users WHERE role='delivery'"),
        "orders": one("SELECT COUNT(*) FROM orders"),
        "delivered_orders": one("SELECT COUNT(*) FROM orders WHERE status='DELIVERED'"),
        "revenue": one("SELECT COALESCE(ROUND(SUM(total),2),0) FROM orders WHERE payment_status='PAID'"),
        "open_complaints": one("SELECT COUNT(*) FROM complaints WHERE status='OPEN'"),
    }


@router.get("/users")
def list_users(role: str | None = Query(default=None), user: dict = Depends(admin),
               conn: sqlite3.Connection = Depends(get_db)):
    sql, params = "SELECT id, name, email, phone, role, is_active, created_at FROM users", []
    if role:
        sql += " WHERE role = ?"
        params.append(role)
    sql += " ORDER BY id"
    return [dict(r) | {"is_active": bool(r["is_active"])} for r in conn.execute(sql, params)]


@router.patch("/users/{user_id}/active")
def set_user_active(user_id: int, body: ActiveIn, user: dict = Depends(admin),
                    conn: sqlite3.Connection = Depends(get_db)):
    if user_id == user["id"]:
        raise HTTPException(400, "You cannot deactivate your own account")
    target = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if target is None:
        raise HTTPException(404, "User not found")
    conn.execute("UPDATE users SET is_active = ? WHERE id = ?", (int(body.is_active), user_id))
    if not body.is_active:
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))  # force logout
    conn.commit()
    return {"id": user_id, "is_active": body.is_active}


@router.get("/restaurants")
def list_restaurants(user: dict = Depends(admin), conn: sqlite3.Connection = Depends(get_db)):
    return [dict(r) | {"is_open": bool(r["is_open"]), "is_active": bool(r["is_active"])}
            for r in conn.execute(
                """SELECT r.*, u.name AS owner_name, u.email AS owner_email,
                          (SELECT COUNT(*) FROM menu_items m WHERE m.restaurant_id = r.id) AS item_count,
                          (SELECT COUNT(*) FROM orders o WHERE o.restaurant_id = r.id) AS order_count
                   FROM restaurants r JOIN users u ON u.id = r.owner_id ORDER BY r.id""")]


@router.patch("/restaurants/{restaurant_id}/active")
def set_restaurant_active(restaurant_id: int, body: ActiveIn, user: dict = Depends(admin),
                          conn: sqlite3.Connection = Depends(get_db)):
    r = conn.execute("SELECT * FROM restaurants WHERE id = ?", (restaurant_id,)).fetchone()
    if r is None:
        raise HTTPException(404, "Restaurant not found")
    conn.execute("UPDATE restaurants SET is_active = ? WHERE id = ?",
                 (int(body.is_active), restaurant_id))
    notify(conn, r["owner_id"], f"Your restaurant {r['name']} was "
                                f"{'activated' if body.is_active else 'deactivated'} by the admin.")
    conn.commit()
    return {"id": restaurant_id, "is_active": body.is_active}


@router.get("/complaints")
def list_complaints(status: str | None = Query(default=None), user: dict = Depends(admin),
                    conn: sqlite3.Connection = Depends(get_db)):
    sql = ("SELECT c.*, u.name AS customer_name, u.email AS customer_email "
           "FROM complaints c JOIN users u ON u.id = c.user_id")
    params = []
    if status:
        sql += " WHERE c.status = ?"
        params.append(status.upper())
    sql += " ORDER BY CASE c.status WHEN 'OPEN' THEN 0 ELSE 1 END, c.id DESC"
    return [dict(r) for r in conn.execute(sql, params)]


@router.patch("/complaints/{complaint_id}/resolve")
def resolve_complaint(complaint_id: int, body: ComplaintResolveIn, user: dict = Depends(admin),
                      conn: sqlite3.Connection = Depends(get_db)):
    c = conn.execute("SELECT * FROM complaints WHERE id = ?", (complaint_id,)).fetchone()
    if c is None:
        raise HTTPException(404, "Complaint not found")
    if c["status"] == "RESOLVED":
        raise HTTPException(409, "Complaint is already resolved")
    conn.execute("UPDATE complaints SET status = 'RESOLVED', admin_response = ?, "
                 "resolved_at = datetime('now','localtime') WHERE id = ?",
                 (body.response, complaint_id))
    notify(conn, c["user_id"], f"Your complaint #{complaint_id} was resolved: {body.response}")
    conn.commit()
    return dict(conn.execute("SELECT * FROM complaints WHERE id = ?", (complaint_id,)).fetchone())
