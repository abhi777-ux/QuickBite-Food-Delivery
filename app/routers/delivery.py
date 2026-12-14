"""FR8: delivery partner receives tasks, navigates and marks orders delivered."""
import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from ..database import get_db
from ..deps import require_role
from ..services import notify, order_detail, set_order_status

router = APIRouter(prefix="/api/delivery", tags=["FR8 Delivery"])
partner = require_role("delivery")

CLAIMABLE = ("ACCEPTED", "PREPARING", "READY")


def _my_task(conn, order_id, user_id):
    o = conn.execute("SELECT * FROM orders WHERE id = ? AND delivery_partner_id = ?",
                     (order_id, user_id)).fetchone()
    if o is None:
        raise HTTPException(404, "Task not found")
    return o


@router.get("/available")
def available_tasks(user: dict = Depends(partner), conn: sqlite3.Connection = Depends(get_db)):
    ids = [r[0] for r in conn.execute(
        f"SELECT id FROM orders WHERE delivery_partner_id IS NULL "
        f"AND status IN ({','.join('?' * len(CLAIMABLE))}) ORDER BY id", CLAIMABLE)]
    return [order_detail(conn, i) for i in ids]


@router.get("/tasks")
def my_tasks(user: dict = Depends(partner), conn: sqlite3.Connection = Depends(get_db)):
    ids = [r[0] for r in conn.execute(
        "SELECT id FROM orders WHERE delivery_partner_id = ? ORDER BY "
        "CASE WHEN status = 'DELIVERED' THEN 1 ELSE 0 END, id DESC", (user["id"],))]
    tasks = [order_detail(conn, i) for i in ids]
    delivered = [t for t in tasks if t["status"] == "DELIVERED"]
    return {
        "active": [t for t in tasks if t["status"] != "DELIVERED"],
        "delivered": delivered,
        "delivered_count": len(delivered),
        "earnings": round(sum(t["delivery_fee"] for t in delivered), 2),
    }


@router.post("/tasks/{order_id}/accept")
def accept_task(order_id: int, user: dict = Depends(partner),
                conn: sqlite3.Connection = Depends(get_db)):
    # Single conditional UPDATE so two partners can never claim the same order.
    cur = conn.execute(
        f"UPDATE orders SET delivery_partner_id = ?, updated_at = datetime('now','localtime') "
        f"WHERE id = ? AND delivery_partner_id IS NULL "
        f"AND status IN ({','.join('?' * len(CLAIMABLE))})",
        (user["id"], order_id, *CLAIMABLE),
    )
    if cur.rowcount == 0:
        if conn.execute("SELECT 1 FROM orders WHERE id = ?", (order_id,)).fetchone() is None:
            raise HTTPException(404, "Task not found")
        raise HTTPException(409, "This task is no longer available")
    o = conn.execute("SELECT customer_id FROM orders WHERE id = ?", (order_id,)).fetchone()
    notify(conn, o["customer_id"],
           f"Order #{order_id}: {user['name']} will deliver your order.", order_id)
    conn.commit()
    return order_detail(conn, order_id)


@router.post("/tasks/{order_id}/pickup")
def pickup(order_id: int, user: dict = Depends(partner),
           conn: sqlite3.Connection = Depends(get_db)):
    o = _my_task(conn, order_id, user["id"])
    if o["status"] != "READY":
        raise HTTPException(409, "The restaurant has not marked this order ready yet")
    set_order_status(conn, order_id, "PICKED_UP")
    notify(conn, o["customer_id"], f"Order #{order_id} is out for delivery.", order_id)
    conn.commit()
    return order_detail(conn, order_id)


@router.post("/tasks/{order_id}/deliver")
def deliver(order_id: int, user: dict = Depends(partner),
            conn: sqlite3.Connection = Depends(get_db)):
    o = _my_task(conn, order_id, user["id"])
    if o["status"] != "PICKED_UP":
        raise HTTPException(409, "Pick up the order before marking it delivered")
    set_order_status(conn, order_id, "DELIVERED")
    if o["payment_method"] == "COD":
        conn.execute("UPDATE orders SET payment_status = 'PAID' WHERE id = ?", (order_id,))
        conn.execute("UPDATE payments SET status = 'SUCCESS', detail = 'Cash collected on delivery' "
                     "WHERE order_id = ?", (order_id,))
    owner_id = conn.execute("SELECT owner_id FROM restaurants WHERE id = ?",
                            (o["restaurant_id"],)).fetchone()[0]
    notify(conn, o["customer_id"], f"Order #{order_id} has been delivered. Enjoy your meal!", order_id)
    notify(conn, owner_id, f"Order #{order_id} was delivered.", order_id)
    conn.commit()
    return order_detail(conn, order_id)
