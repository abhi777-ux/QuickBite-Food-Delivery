"""FR7: Accept or reject incoming orders and update preparation status (Restaurant)."""
from conftest import advance, place_order


def test_new_order_visible_to_restaurant(client, customer, burger_owner):
    """Customer orders from Burger Point; owner opens incoming orders.
    Expected: the order is listed with status PLACED and the owner has a notification."""
    o = place_order(client, customer)
    orders = client.get("/api/owner/orders", headers=burger_owner).json()
    assert orders[0]["id"] == o["id"] and orders[0]["status"] == "PLACED"
    notes = client.get("/api/notifications", headers=burger_owner).json()["items"]
    assert any(f"New order #{o['id']}" in n["message"] for n in notes)


def test_accept_order(client, customer, burger_owner):
    """Owner accepts the order.
    Expected: status ACCEPTED, customer receives 'Accepted by restaurant' notification."""
    o = place_order(client, customer)
    r = client.patch(f"/api/owner/orders/{o['id']}/status", json={"status": "ACCEPTED"}, headers=burger_owner)
    assert r.status_code == 200 and r.json()["status"] == "ACCEPTED"
    msgs = [n["message"] for n in client.get("/api/notifications", headers=customer).json()["items"]]
    assert any("Accepted by restaurant" in m for m in msgs)


def test_preparation_flow(client, customer, burger_owner):
    """Owner moves the order ACCEPTED -> PREPARING -> READY.
    Expected: each step succeeds and the final status is READY."""
    o = place_order(client, customer)
    advance(client, burger_owner, o["id"], "ACCEPTED", "PREPARING", "READY")
    assert client.get(f"/api/orders/{o['id']}", headers=customer).json()["status"] == "READY"


def test_invalid_transition_rejected(client, customer, burger_owner):
    """Owner tries PLACED -> READY, then ACCEPTED -> ACCEPTED.
    Expected: 409 Conflict for both (steps cannot be skipped or repeated)."""
    o = place_order(client, customer)
    url = f"/api/owner/orders/{o['id']}/status"
    assert client.patch(url, json={"status": "READY"}, headers=burger_owner).status_code == 409
    advance(client, burger_owner, o["id"], "ACCEPTED")
    assert client.patch(url, json={"status": "ACCEPTED"}, headers=burger_owner).status_code == 409


def test_owner_cannot_mark_delivered(client, customer, burger_owner):
    """Owner sends status DELIVERED (only the delivery partner may do this).
    Expected: 422 validation error."""
    o = place_order(client, customer)
    r = client.patch(f"/api/owner/orders/{o['id']}/status", json={"status": "DELIVERED"}, headers=burger_owner)
    assert r.status_code == 422


def test_reject_paid_order_is_refunded(client, customer, burger_owner, db):
    """Owner rejects an order paid by UPI.
    Expected: status REJECTED, payment_status REFUNDED (orders + payments tables), customer told about refund."""
    o = place_order(client, customer, method="UPI", upi_id="riya@okaxis")
    advance(client, burger_owner, o["id"], "REJECTED")
    d = client.get(f"/api/orders/{o['id']}", headers=customer).json()
    assert (d["status"], d["payment_status"]) == ("REJECTED", "REFUNDED")
    assert db.execute("SELECT status FROM payments WHERE order_id=?", (o["id"],)).fetchone()[0] == "REFUNDED"
    msgs = [n["message"] for n in client.get("/api/notifications", headers=customer).json()["items"]]
    assert any("refunded" in m for m in msgs)


def test_reject_cod_order_cancels_payment(client, customer, burger_owner):
    """Owner rejects a cash-on-delivery order.
    Expected: payment_status CANCELLED, and no further status change is allowed (409)."""
    o = place_order(client, customer, method="COD")
    advance(client, burger_owner, o["id"], "REJECTED")
    assert client.get(f"/api/orders/{o['id']}", headers=customer).json()["payment_status"] == "CANCELLED"
    r = client.patch(f"/api/owner/orders/{o['id']}/status", json={"status": "ACCEPTED"}, headers=burger_owner)
    assert r.status_code == 409


def test_other_restaurant_cannot_see_or_update(client, customer, owner):
    """Biryani House owner tries to see / update a Burger Point order.
    Expected: not in their list, update gives 404, order detail gives 404."""
    o = place_order(client, customer)
    assert client.get("/api/owner/orders", headers=owner).json() == []
    assert client.patch(f"/api/owner/orders/{o['id']}/status", json={"status": "ACCEPTED"},
                        headers=owner).status_code == 404
    assert client.get(f"/api/orders/{o['id']}", headers=owner).status_code == 404


def test_filter_orders_by_status(client, customer, burger_owner):
    """Two orders; one accepted. Owner filters by status=ACCEPTED.
    Expected: only the accepted order is returned."""
    o1 = place_order(client, customer)
    place_order(client, customer)
    advance(client, burger_owner, o1["id"], "ACCEPTED")
    rows = client.get("/api/owner/orders", params={"status": "accepted"}, headers=burger_owner).json()
    assert [r["id"] for r in rows] == [o1["id"]]


def test_status_change_on_unknown_order(client, burger_owner):
    """Owner updates order id 999.
    Expected: 404."""
    assert client.patch("/api/owner/orders/999/status", json={"status": "ACCEPTED"},
                        headers=burger_owner).status_code == 404
