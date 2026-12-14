"""FR6: restaurant manages menu items, prices and availability.
FR7: restaurant accepts / rejects orders and updates preparation status."""
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Query

from ..database import get_db
from ..deps import require_role
from ..schemas import MenuItemIn, MenuItemUpdateIn, OrderStatusIn, RestaurantUpdateIn
from ..services import STATUS_LABELS, notify, order_detail, set_order_status

router = APIRouter(prefix="/api/owner", tags=["FR6/FR7 Restaurant"])
owner = require_role("restaurant")

# Allowed status changes for the restaurant (FR7)
TRANSITIONS = {
    "PLACED": {"ACCEPTED", "REJECTED"},
    "ACCEPTED": {"PREPARING"},
    "PREPARING": {"READY"},
}


def my_restaurant(conn, user) -> sqlite3.Row:
    r = conn.execute("SELECT * FROM restaurants WHERE owner_id = ?", (user["id"],)).fetchone()
    if r is None:
        raise HTTPException(404, "No restaurant is linked to this account")
    return r


def _menu_item(conn, restaurant_id, item_id):
    m = conn.execute("SELECT * FROM menu_items WHERE id = ? AND restaurant_id = ?",
                     (item_id, restaurant_id)).fetchone()
    if m is None:
        raise HTTPException(404, "Menu item not found")
    return dict(m) | {"is_veg": bool(m["is_veg"]), "is_available": bool(m["is_available"])}


def _restaurant_out(r) -> dict:
    return dict(r) | {"is_open": bool(r["is_open"]), "is_active": bool(r["is_active"])}


@router.get("/restaurant")
def get_restaurant(user: dict = Depends(owner), conn: sqlite3.Connection = Depends(get_db)):
    return _restaurant_out(my_restaurant(conn, user))


@router.put("/restaurant")
def update_restaurant(body: RestaurantUpdateIn, user: dict = Depends(owner),
                      conn: sqlite3.Connection = Depends(get_db)):
    r = my_restaurant(conn, user)
    changes = body.model_dump(exclude_none=True)
    if not changes:
        raise HTTPException(400, "Nothing to update")
    sets = ", ".join(f"{k} = ?" for k in changes)
    conn.execute(f"UPDATE restaurants SET {sets} WHERE id = ?", (*changes.values(), r["id"]))
    conn.commit()
    return _restaurant_out(my_restaurant(conn, user))


# ---------------- FR6 menu ----------------
@router.get("/menu")
def list_menu(user: dict = Depends(owner), conn: sqlite3.Connection = Depends(get_db)):
    r = my_restaurant(conn, user)
    return [dict(m) | {"is_veg": bool(m["is_veg"]), "is_available": bool(m["is_available"])}
            for m in conn.execute("SELECT * FROM menu_items WHERE restaurant_id = ? "
                                  "ORDER BY category, name", (r["id"],))]


@router.post("/menu", status_code=201)
def add_menu_item(body: MenuItemIn, user: dict = Depends(owner),
                  conn: sqlite3.Connection = Depends(get_db)):
    r = my_restaurant(conn, user)
    if conn.execute("SELECT 1 FROM menu_items WHERE restaurant_id = ? AND lower(name) = lower(?)",
                    (r["id"], body.name)).fetchone():
        raise HTTPException(409, "An item with this name already exists on your menu")
    cur = conn.execute(
        "INSERT INTO menu_items (restaurant_id, name, description, category, price, is_veg, is_available) "
        "VALUES (?,?,?,?,?,?,?)",
        (r["id"], body.name, body.description, body.category, round(body.price, 2),
         int(body.is_veg), int(body.is_available)),
    )
    conn.commit()
    return _menu_item(conn, r["id"], cur.lastrowid)


@router.put("/menu/{item_id}")
def update_menu_item(item_id: int, body: MenuItemUpdateIn, user: dict = Depends(owner),
                     conn: sqlite3.Connection = Depends(get_db)):
    r = my_restaurant(conn, user)
    _menu_item(conn, r["id"], item_id)
    changes = body.model_dump(exclude_none=True)
    if not changes:
        raise HTTPException(400, "Nothing to update")
    if "name" in changes and conn.execute(
            "SELECT 1 FROM menu_items WHERE restaurant_id = ? AND lower(name) = lower(?) AND id != ?",
            (r["id"], changes["name"], item_id)).fetchone():
        raise HTTPException(409, "An item with this name already exists on your menu")
    for k in ("is_veg", "is_available"):
        if k in changes:
            changes[k] = int(changes[k])
    if "price" in changes:
        changes["price"] = round(changes["price"], 2)
    sets = ", ".join(f"{k} = ?" for k in changes)
    conn.execute(f"UPDATE menu_items SET {sets} WHERE id = ?", (*changes.values(), item_id))
    conn.commit()
    return _menu_item(conn, r["id"], item_id)


@router.delete("/menu/{item_id}")
def delete_menu_item(item_id: int, user: dict = Depends(owner),
                     conn: sqlite3.Connection = Depends(get_db)):
    r = my_restaurant(conn, user)
    _menu_item(conn, r["id"], item_id)
    conn.execute("DELETE FROM menu_items WHERE id = ?", (item_id,))  # cart rows cascade
    conn.commit()
    return {"message": "Menu item deleted"}


# ---------------- FR7 orders ----------------
@router.get("/orders")
def restaurant_orders(status: str | None = Query(default=None), user: dict = Depends(owner),
                      conn: sqlite3.Connection = Depends(get_db)):
    r = my_restaurant(conn, user)
    sql, params = "SELECT id FROM orders WHERE restaurant_id = ?", [r["id"]]
    if status:
        sql += " AND status = ?"
        params.append(status.upper())
    sql += " ORDER BY id DESC"
    return [order_detail(conn, row[0]) for row in conn.execute(sql, params)]


@router.patch("/orders/{order_id}/status")
def update_order_status(order_id: int, body: OrderStatusIn, user: dict = Depends(owner),
                        conn: sqlite3.Connection = Depends(get_db)):
    r = my_restaurant(conn, user)
    o = conn.execute("SELECT * FROM orders WHERE id = ? AND restaurant_id = ?",
                     (order_id, r["id"])).fetchone()
    if o is None:
        raise HTTPException(404, "Order not found")
    if body.status not in TRANSITIONS.get(o["status"], set()):
        raise HTTPException(409, f"Cannot change an order from {o['status']} to {body.status}")

    set_order_status(conn, order_id, body.status)
    if body.status == "REJECTED":
        new_pay = "REFUNDED" if o["payment_status"] == "PAID" else "CANCELLED"
        conn.execute("UPDATE orders SET payment_status = ? WHERE id = ?", (new_pay, order_id))
        conn.execute("UPDATE payments SET status = ? WHERE order_id = ?", (new_pay, order_id))
        msg = f"Order #{order_id} was rejected by {r['name']}."
        if new_pay == "REFUNDED":
            msg += f" Rs {o['total']:.0f} will be refunded."
    else:
        msg = f"Order #{order_id}: {STATUS_LABELS[body.status]}."
    notify(conn, o["customer_id"], msg, order_id)
    if o["delivery_partner_id"] and body.status == "READY":
        notify(conn, o["delivery_partner_id"],
               f"Order #{order_id} is ready for pickup at {r['name']}.", order_id)
    conn.commit()
    return order_detail(conn, order_id)
