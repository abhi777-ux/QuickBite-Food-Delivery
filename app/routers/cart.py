"""FR3: add items, change quantity, remove items.
FR4: every response carries the delivery fee, ETA and total."""
import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from .. import pricing
from ..database import get_db
from ..deps import require_role
from ..schemas import CartAddIn, CartQtyIn
from ..services import cart_summary

router = APIRouter(prefix="/api/cart", tags=["FR3/FR4 Cart"])
customer = require_role("customer")


@router.get("")
def get_cart(user: dict = Depends(customer), conn: sqlite3.Connection = Depends(get_db)):
    return cart_summary(conn, user["id"])


@router.post("/items")
def add_item(body: CartAddIn, user: dict = Depends(customer),
             conn: sqlite3.Connection = Depends(get_db)):
    item = conn.execute(
        """SELECT m.*, r.name AS restaurant_name, r.is_open, r.is_active
           FROM menu_items m JOIN restaurants r ON r.id = m.restaurant_id WHERE m.id = ?""",
        (body.menu_item_id,),
    ).fetchone()
    if item is None or not item["is_active"]:
        raise HTTPException(404, "Menu item not found")
    if not item["is_available"]:
        raise HTTPException(400, f"{item['name']} is currently unavailable")
    if not item["is_open"]:
        raise HTTPException(400, f"{item['restaurant_name']} is closed right now")

    other = conn.execute(
        """SELECT r.name FROM cart_items c JOIN menu_items m ON m.id = c.menu_item_id
           JOIN restaurants r ON r.id = m.restaurant_id
           WHERE c.user_id = ? AND m.restaurant_id != ? LIMIT 1""",
        (user["id"], item["restaurant_id"]),
    ).fetchone()
    if other:
        raise HTTPException(409, f"Your cart has items from {other['name']}. "
                                 "Clear the cart to order from another restaurant.")

    existing = conn.execute("SELECT qty FROM cart_items WHERE user_id = ? AND menu_item_id = ?",
                            (user["id"], body.menu_item_id)).fetchone()
    new_qty = body.qty + (existing["qty"] if existing else 0)
    if new_qty > pricing.MAX_QTY_PER_ITEM:
        raise HTTPException(400, f"You can order at most {pricing.MAX_QTY_PER_ITEM} of one item")
    if existing:
        conn.execute("UPDATE cart_items SET qty = ? WHERE user_id = ? AND menu_item_id = ?",
                     (new_qty, user["id"], body.menu_item_id))
    else:
        conn.execute("INSERT INTO cart_items (user_id, menu_item_id, qty) VALUES (?,?,?)",
                     (user["id"], body.menu_item_id, body.qty))
    conn.commit()
    return cart_summary(conn, user["id"])


@router.patch("/items/{menu_item_id}")
def set_quantity(menu_item_id: int, body: CartQtyIn, user: dict = Depends(customer),
                 conn: sqlite3.Connection = Depends(get_db)):
    """Quantity + / - control. Setting quantity to 0 removes the item."""
    if not conn.execute("SELECT 1 FROM cart_items WHERE user_id = ? AND menu_item_id = ?",
                        (user["id"], menu_item_id)).fetchone():
        raise HTTPException(404, "Item is not in your cart")
    if body.qty == 0:
        conn.execute("DELETE FROM cart_items WHERE user_id = ? AND menu_item_id = ?",
                     (user["id"], menu_item_id))
    else:
        conn.execute("UPDATE cart_items SET qty = ? WHERE user_id = ? AND menu_item_id = ?",
                     (body.qty, user["id"], menu_item_id))
    conn.commit()
    return cart_summary(conn, user["id"])


@router.delete("/items/{menu_item_id}")
def remove_item(menu_item_id: int, user: dict = Depends(customer),
                conn: sqlite3.Connection = Depends(get_db)):
    cur = conn.execute("DELETE FROM cart_items WHERE user_id = ? AND menu_item_id = ?",
                       (user["id"], menu_item_id))
    if cur.rowcount == 0:
        raise HTTPException(404, "Item is not in your cart")
    conn.commit()
    return cart_summary(conn, user["id"])


@router.delete("")
def clear_cart(user: dict = Depends(customer), conn: sqlite3.Connection = Depends(get_db)):
    conn.execute("DELETE FROM cart_items WHERE user_id = ?", (user["id"],))
    conn.commit()
    return cart_summary(conn, user["id"])
