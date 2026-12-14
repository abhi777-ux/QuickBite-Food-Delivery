"""Shared helpers used by several routers."""
import sqlite3
from urllib.parse import quote_plus

from fastapi import HTTPException

from . import pricing

STATUS_LABELS = {
    "PLACED": "Order placed",
    "ACCEPTED": "Accepted by restaurant",
    "REJECTED": "Rejected by restaurant",
    "PREPARING": "Being prepared",
    "READY": "Ready for pickup",
    "PICKED_UP": "Out for delivery",
    "DELIVERED": "Delivered",
}


def notify(conn: sqlite3.Connection, user_id: int, message: str, order_id: int | None = None):
    conn.execute(
        "INSERT INTO notifications (user_id, order_id, message) VALUES (?,?,?)",
        (user_id, order_id, message),
    )


def set_order_status(conn: sqlite3.Connection, order_id: int, status: str):
    conn.execute(
        "UPDATE orders SET status = ?, updated_at = datetime('now','localtime') WHERE id = ?",
        (status, order_id),
    )
    conn.execute("INSERT INTO order_events (order_id, status) VALUES (?,?)", (order_id, status))


def cart_summary(conn: sqlite3.Connection, user_id: int) -> dict:
    rows = conn.execute(
        """SELECT c.menu_item_id, c.qty, m.name, m.price, m.is_veg, m.is_available,
                  r.id AS restaurant_id, r.name AS restaurant_name,
                  r.is_open, r.is_active
           FROM cart_items c
           JOIN menu_items m ON m.id = c.menu_item_id
           JOIN restaurants r ON r.id = m.restaurant_id
           WHERE c.user_id = ? ORDER BY c.id""",
        (user_id,),
    ).fetchall()
    items = [{
        "menu_item_id": r["menu_item_id"], "name": r["name"], "price": r["price"],
        "qty": r["qty"], "is_veg": bool(r["is_veg"]),
        "is_available": bool(r["is_available"]),
        "line_total": round(r["price"] * r["qty"], 2),
    } for r in rows]
    summary = pricing.summarize((i["price"], i["qty"]) for i in items)
    restaurant = None
    if rows:
        restaurant = {"id": rows[0]["restaurant_id"], "name": rows[0]["restaurant_name"],
                      "is_open": bool(rows[0]["is_open"]) and bool(rows[0]["is_active"])}
    return {"items": items, "restaurant": restaurant, **summary}


def navigation_url(origin: str, destination: str) -> str:
    return ("https://www.google.com/maps/dir/?api=1"
            f"&origin={quote_plus(origin)}&destination={quote_plus(destination)}")


def order_detail(conn: sqlite3.Connection, order_id: int) -> dict:
    o = conn.execute(
        """SELECT o.*, r.name AS restaurant_name, r.address AS restaurant_address,
                  r.owner_id AS restaurant_owner_id,
                  cu.name AS customer_name, cu.phone AS customer_phone,
                  dp.name AS partner_name, dp.phone AS partner_phone
           FROM orders o
           JOIN restaurants r ON r.id = o.restaurant_id
           JOIN users cu ON cu.id = o.customer_id
           LEFT JOIN users dp ON dp.id = o.delivery_partner_id
           WHERE o.id = ?""",
        (order_id,),
    ).fetchone()
    if o is None:
        raise HTTPException(404, "Order not found")
    d = dict(o)
    d["status_label"] = STATUS_LABELS.get(d["status"], d["status"])
    d["items"] = [dict(r) for r in conn.execute(
        "SELECT menu_item_id, name, price, qty FROM order_items WHERE order_id = ? ORDER BY id",
        (order_id,))]
    d["events"] = [dict(r) for r in conn.execute(
        "SELECT status, created_at FROM order_events WHERE order_id = ? ORDER BY id",
        (order_id,))]
    pay = conn.execute("SELECT method, amount, status, txn_ref, detail FROM payments WHERE order_id = ?",
                       (order_id,)).fetchone()
    d["payment"] = dict(pay) if pay else None
    d["navigation_url"] = navigation_url(d["restaurant_address"], d["delivery_address"])
    return d
