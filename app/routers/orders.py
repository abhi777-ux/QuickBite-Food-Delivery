"""FR5: checkout and payment.  FR9: order tracking.  FR10 (customer side): complaints."""
import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from ..database import get_db
from ..deps import get_current_user, require_role
from ..payment import PaymentError, process_payment
from ..schemas import CheckoutIn, ComplaintIn
from ..services import cart_summary, notify, order_detail

router = APIRouter(prefix="/api", tags=["FR5/FR9 Orders"])
customer = require_role("customer")


@router.post("/orders/checkout", status_code=201)
def checkout(body: CheckoutIn, user: dict = Depends(customer),
             conn: sqlite3.Connection = Depends(get_db)):
    cart = cart_summary(conn, user["id"])
    if not cart["items"]:
        raise HTTPException(400, "Your cart is empty")
    if not cart["restaurant"]["is_open"]:
        raise HTTPException(400, f"{cart['restaurant']['name']} is not accepting orders right now")
    unavailable = [i["name"] for i in cart["items"] if not i["is_available"]]
    if unavailable:
        raise HTTPException(400, "Remove unavailable items first: " + ", ".join(unavailable))

    addr = conn.execute("SELECT * FROM addresses WHERE id = ? AND user_id = ?",
                        (body.address_id, user["id"])).fetchone()
    if addr is None:
        raise HTTPException(404, "Delivery address not found")
    address_text = f"{addr['line']}, {addr['city']} {addr['pincode']}"

    # NFR Reliability: if payment fails nothing is written and the cart stays intact.
    try:
        result = process_payment(
            body.payment_method, cart["total"], upi_id=body.upi_id,
            card_number=body.card_number, card_expiry=body.card_expiry,
            card_cvv=body.card_cvv, card_name=body.card_name)
    except PaymentError as exc:
        raise HTTPException(402, str(exc))

    payment_status = "PAID" if result.status == "SUCCESS" else "PENDING"
    cur = conn.execute(
        """INSERT INTO orders (customer_id, restaurant_id, delivery_address, subtotal,
                               delivery_fee, total, eta_minutes, payment_method, payment_status)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (user["id"], cart["restaurant"]["id"], address_text, cart["subtotal"],
         cart["delivery_fee"], cart["total"], cart["eta_minutes"],
         body.payment_method, payment_status),
    )
    order_id = cur.lastrowid
    conn.executemany(
        "INSERT INTO order_items (order_id, menu_item_id, name, price, qty) VALUES (?,?,?,?,?)",
        [(order_id, i["menu_item_id"], i["name"], i["price"], i["qty"]) for i in cart["items"]],
    )
    conn.execute("INSERT INTO order_events (order_id, status) VALUES (?, 'PLACED')", (order_id,))
    conn.execute(
        "INSERT INTO payments (order_id, method, amount, status, txn_ref, detail) VALUES (?,?,?,?,?,?)",
        (order_id, body.payment_method, cart["total"], result.status, result.txn_ref, result.detail),
    )
    conn.execute("DELETE FROM cart_items WHERE user_id = ?", (user["id"],))

    owner_id = conn.execute("SELECT owner_id FROM restaurants WHERE id = ?",
                            (cart["restaurant"]["id"],)).fetchone()[0]
    notify(conn, user["id"], f"Order #{order_id} placed with {cart['restaurant']['name']}. "
                             f"Estimated delivery in {cart['eta_minutes']} min.", order_id)
    notify(conn, owner_id, f"New order #{order_id}: Rs {cart['total']:.0f} "
                           f"({body.payment_method}). Please accept or reject.", order_id)
    conn.commit()
    return order_detail(conn, order_id)


@router.get("/orders")
def my_orders(user: dict = Depends(customer), conn: sqlite3.Connection = Depends(get_db)):
    ids = [r[0] for r in conn.execute(
        "SELECT id FROM orders WHERE customer_id = ? ORDER BY id DESC", (user["id"],))]
    return [order_detail(conn, i) for i in ids]


@router.get("/orders/{order_id}")
def get_order(order_id: int, user: dict = Depends(get_current_user),
              conn: sqlite3.Connection = Depends(get_db)):
    """FR9: track one order. Visible to its customer, restaurant, delivery partner and admin."""
    d = order_detail(conn, order_id)
    allowed = (
        user["role"] == "admin"
        or (user["role"] == "customer" and d["customer_id"] == user["id"])
        or (user["role"] == "restaurant" and d["restaurant_owner_id"] == user["id"])
        or (user["role"] == "delivery" and d["delivery_partner_id"] == user["id"])
    )
    if not allowed:
        raise HTTPException(404, "Order not found")
    return d


# ---------------- complaints (customer side of FR10) ----------------
@router.post("/complaints", status_code=201)
def raise_complaint(body: ComplaintIn, user: dict = Depends(customer),
                    conn: sqlite3.Connection = Depends(get_db)):
    if body.order_id is not None and not conn.execute(
            "SELECT 1 FROM orders WHERE id = ? AND customer_id = ?",
            (body.order_id, user["id"])).fetchone():
        raise HTTPException(404, "Order not found")
    cur = conn.execute(
        "INSERT INTO complaints (user_id, order_id, subject, description) VALUES (?,?,?,?)",
        (user["id"], body.order_id, body.subject, body.description),
    )
    for (admin_id,) in conn.execute("SELECT id FROM users WHERE role = 'admin' AND is_active = 1"):
        notify(conn, admin_id, f"New complaint #{cur.lastrowid}: {body.subject}")
    conn.commit()
    return dict(conn.execute("SELECT * FROM complaints WHERE id = ?", (cur.lastrowid,)).fetchone())


@router.get("/complaints")
def my_complaints(user: dict = Depends(customer), conn: sqlite3.Connection = Depends(get_db)):
    return [dict(r) for r in conn.execute(
        "SELECT * FROM complaints WHERE user_id = ? ORDER BY id DESC", (user["id"],))]
