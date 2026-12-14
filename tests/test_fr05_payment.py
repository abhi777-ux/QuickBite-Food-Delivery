"""FR5: Pay online (UPI, card) or cash on delivery (Customer).
The gateway is simulated; failures must leave the cart intact (NFR Reliability)."""
from datetime import date

import pytest

from app.payment import PaymentError, _check_expiry, luhn_ok, process_payment
from conftest import BURGER, FRIES, place_order

GOOD_CARD = "4111 1111 1111 1111"
FUTURE = f"12/{(date.today().year + 3) % 100:02d}"


def _fill(client, h):
    client.post("/api/cart/items", json={"menu_item_id": BURGER}, headers=h)
    client.post("/api/cart/items", json={"menu_item_id": FRIES}, headers=h)


def _checkout(client, h, **body):
    return client.post("/api/orders/checkout", json={"address_id": 1, **body}, headers=h)


def test_cod_order(client, customer, db):
    """Place an order with Cash on Delivery.
    Expected: 201, status PLACED, payment PENDING, totals copied from the cart, cart emptied."""
    o = place_order(client, customer, method="COD")
    assert (o["status"], o["payment_status"], o["total"]) == ("PLACED", "PENDING", 328)
    assert {i["name"]: i["qty"] for i in o["items"]} == {"Burger": 1, "Fries": 1}
    assert client.get("/api/cart", headers=customer).json()["items"] == []
    assert db.execute("SELECT COUNT(*) FROM order_items WHERE order_id=?", (o["id"],)).fetchone()[0] == 2


def test_upi_payment_success(client, customer):
    """Pay with a valid UPI ID (riya@okaxis).
    Expected: 201, payment_status PAID, a transaction reference starting with 'UPI'."""
    o = place_order(client, customer, method="UPI", upi_id="riya@okaxis")
    assert o["payment_status"] == "PAID" and o["payment"]["txn_ref"].startswith("UPI")


def test_upi_invalid_format(client, customer):
    """Pay with a malformed UPI ID ('riya').
    Expected: 402 'Enter a valid UPI ID'."""
    _fill(client, customer)
    r = _checkout(client, customer, payment_method="UPI", upi_id="riya")
    assert r.status_code == 402 and "valid UPI" in r.json()["detail"]


def test_failed_payment_keeps_cart_and_creates_no_order(client, customer, db):
    """Pay with the test UPI ID that is always declined (fail@upi).
    Expected: 402 declined, cart still has both items, no order or payment row is written."""
    _fill(client, customer)
    r = _checkout(client, customer, payment_method="UPI", upi_id="fail@upi")
    assert r.status_code == 402 and "declined" in r.json()["detail"]
    assert client.get("/api/cart", headers=customer).json()["item_count"] == 2
    assert db.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 0
    assert db.execute("SELECT COUNT(*) FROM payments").fetchone()[0] == 0


def test_card_payment_success_stores_only_last4(client, customer, db):
    """Pay with a valid test card 4111 1111 1111 1111.
    Expected: 201 PAID; the DB keeps only 'Card ending 1111', never the full number or CVV."""
    o = place_order(client, customer, method="CARD", card_number=GOOD_CARD,
                    card_expiry=FUTURE, card_cvv="123", card_name="Riya Sen")
    assert o["payment_status"] == "PAID" and o["payment"]["detail"] == "Card ending 1111"
    dump = "\n".join(db.iterdump())
    assert "4111111111111111" not in dump and "4111 1111 1111 1111" not in dump


@pytest.mark.parametrize("card,expiry,cvv,name,msg", [
    ("4111 1111 1111 1112", FUTURE, "123", "Riya", "16-digit"),   # fails Luhn check
    ("4111 1111 1111", FUTURE, "123", "Riya", "16-digit"),        # too short
    (GOOD_CARD, "01/20", "123", "Riya", "expired"),
    (GOOD_CARD, "13/30", "123", "Riya", "month"),
    (GOOD_CARD, "1230", "123", "Riya", "MM/YY"),
    (GOOD_CARD, FUTURE, "12", "Riya", "CVV"),
    (GOOD_CARD, FUTURE, "123", "", "Name"),
    ("4000 0000 0000 0002", FUTURE, "123", "Riya", "declined"),
])
def test_card_validation_errors(client, customer, card, expiry, cvv, name, msg):
    """Pay by card with invalid number / expiry / CVV / name, or the always-declined test card.
    Expected: 402 with a clear message, and the cart stays intact."""
    _fill(client, customer)
    r = _checkout(client, customer, payment_method="CARD", card_number=card,
                  card_expiry=expiry, card_cvv=cvv, card_name=name)
    assert r.status_code == 402 and msg in r.json()["detail"]
    assert client.get("/api/cart", headers=customer).json()["item_count"] == 2


def test_checkout_empty_cart(client, customer):
    """Checkout with an empty cart.
    Expected: 400 'Your cart is empty'."""
    r = _checkout(client, customer, payment_method="COD")
    assert r.status_code == 400 and "empty" in r.json()["detail"]


def test_checkout_with_someone_elses_address(client, other_customer):
    """Another customer checks out using address id 1 (not theirs).
    Expected: 404 'Delivery address not found'."""
    _fill(client, other_customer)
    assert _checkout(client, other_customer, payment_method="COD").status_code == 404


def test_checkout_item_became_unavailable(client, customer, burger_owner):
    """Item is in the cart, then the owner marks it unavailable; customer checks out.
    Expected: 400 asking to remove the unavailable item."""
    _fill(client, customer)
    client.put(f"/api/owner/menu/{FRIES}", json={"is_available": False}, headers=burger_owner)
    r = _checkout(client, customer, payment_method="COD")
    assert r.status_code == 400 and "Fries" in r.json()["detail"]


def test_checkout_restaurant_closed(client, customer, burger_owner):
    """Items in cart, then the restaurant closes; customer checks out.
    Expected: 400 'not accepting orders'."""
    _fill(client, customer)
    client.put("/api/owner/restaurant", json={"is_open": False}, headers=burger_owner)
    assert _checkout(client, customer, payment_method="COD").status_code == 400


def test_checkout_invalid_method(client, customer):
    """Checkout with payment_method 'BITCOIN'.
    Expected: 422 validation error."""
    _fill(client, customer)
    assert _checkout(client, customer, payment_method="BITCOIN").status_code == 422


def test_gateway_unit_checks():
    """Unit test of the simulated gateway (no API).
    Expected: Luhn check works, expiry rules hold, COD is PENDING, zero amount is refused."""
    assert luhn_ok("4111111111111111") and not luhn_ok("4111111111111112")
    _check_expiry("12/30", today=date(2026, 12, 1))
    with pytest.raises(PaymentError):
        _check_expiry("11/26", today=date(2026, 12, 1))
    assert process_payment("COD", 100).status == "PENDING"
    with pytest.raises(PaymentError):
        process_payment("UPI", 0, upi_id="a@b")
