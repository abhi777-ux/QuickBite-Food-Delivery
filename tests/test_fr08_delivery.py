"""FR8: Receive delivery tasks, navigate and mark orders delivered (Delivery partner)."""
from urllib.parse import unquote_plus

from conftest import advance, place_order


def test_placed_order_not_yet_available(client, customer, rider):
    """A new order that the restaurant has not accepted yet.
    Expected: it does NOT appear in the rider's available tasks."""
    place_order(client, customer)
    assert client.get("/api/delivery/available", headers=rider).json() == []


def test_accepted_order_is_available(client, customer, burger_owner, rider):
    """Restaurant accepts the order.
    Expected: it appears in available tasks with pickup and drop addresses."""
    o = place_order(client, customer)
    advance(client, burger_owner, o["id"], "ACCEPTED")
    tasks = client.get("/api/delivery/available", headers=rider).json()
    assert tasks[0]["id"] == o["id"]
    assert "New Town" in tasks[0]["restaurant_address"] and "Salt Lake" in tasks[0]["delivery_address"]


def test_accept_task_and_double_claim_blocked(client, customer, burger_owner, rider, second_rider):
    """Rider 1 accepts the task, then rider 2 tries to accept the same task.
    Expected: rider 1 gets it (200); rider 2 gets 409; customer is told who is delivering."""
    o = place_order(client, customer)
    advance(client, burger_owner, o["id"], "ACCEPTED")
    r = client.post(f"/api/delivery/tasks/{o['id']}/accept", headers=rider)
    assert r.status_code == 200 and r.json()["partner_name"] == "Rahul Das"
    assert client.post(f"/api/delivery/tasks/{o['id']}/accept", headers=second_rider).status_code == 409
    msgs = [n["message"] for n in client.get("/api/notifications", headers=customer).json()["items"]]
    assert any("Rahul Das will deliver" in m for m in msgs)


def test_pickup_before_ready_blocked(client, customer, burger_owner, rider):
    """Rider accepts while the order is PREPARING and tries to pick up.
    Expected: 409 'has not marked this order ready'."""
    o = place_order(client, customer)
    advance(client, burger_owner, o["id"], "ACCEPTED", "PREPARING")
    client.post(f"/api/delivery/tasks/{o['id']}/accept", headers=rider)
    assert client.post(f"/api/delivery/tasks/{o['id']}/pickup", headers=rider).status_code == 409


def test_deliver_before_pickup_blocked(client, customer, burger_owner, rider):
    """Order is READY and assigned; rider presses 'delivered' without picking up.
    Expected: 409."""
    o = place_order(client, customer)
    advance(client, burger_owner, o["id"], "ACCEPTED", "PREPARING", "READY")
    client.post(f"/api/delivery/tasks/{o['id']}/accept", headers=rider)
    assert client.post(f"/api/delivery/tasks/{o['id']}/deliver", headers=rider).status_code == 409


def test_full_delivery_cod_marks_paid(client, customer, burger_owner, rider, db):
    """COD order: rider accepts, picks up when READY and marks delivered.
    Expected: status DELIVERED, payment_status PAID, payments row SUCCESS, timeline has all 6 steps."""
    o = place_order(client, customer, method="COD")
    advance(client, burger_owner, o["id"], "ACCEPTED", "PREPARING", "READY")
    for step in ("accept", "pickup", "deliver"):
        assert client.post(f"/api/delivery/tasks/{o['id']}/{step}", headers=rider).status_code == 200
    d = client.get(f"/api/orders/{o['id']}", headers=customer).json()
    assert (d["status"], d["payment_status"]) == ("DELIVERED", "PAID")
    assert [e["status"] for e in d["events"]] == ["PLACED", "ACCEPTED", "PREPARING", "READY", "PICKED_UP", "DELIVERED"]
    assert db.execute("SELECT status FROM payments WHERE order_id=?", (o["id"],)).fetchone()[0] == "SUCCESS"


def test_navigation_link(client, customer, burger_owner, rider):
    """Rider opens the task's Navigate link.
    Expected: a Google Maps directions URL from the restaurant address to the customer address."""
    o = place_order(client, customer)
    advance(client, burger_owner, o["id"], "ACCEPTED")
    url = client.post(f"/api/delivery/tasks/{o['id']}/accept", headers=rider).json()["navigation_url"]
    assert url.startswith("https://www.google.com/maps/dir/?api=1")
    assert "Action Area I, New Town" in unquote_plus(url) and "DN-12, Sector V" in unquote_plus(url)


def test_other_rider_cannot_act_on_my_task(client, customer, burger_owner, rider, second_rider):
    """Rider 2 tries to pick up an order assigned to rider 1.
    Expected: 404 'Task not found'."""
    o = place_order(client, customer)
    advance(client, burger_owner, o["id"], "ACCEPTED", "PREPARING", "READY")
    client.post(f"/api/delivery/tasks/{o['id']}/accept", headers=rider)
    assert client.post(f"/api/delivery/tasks/{o['id']}/pickup", headers=second_rider).status_code == 404


def test_earnings_and_history(client, customer, burger_owner, rider):
    """Rider completes two deliveries.
    Expected: delivered_count 2, earnings Rs 60 (2 x delivery fee), no active tasks left."""
    for _ in range(2):
        o = place_order(client, customer)
        advance(client, burger_owner, o["id"], "ACCEPTED", "PREPARING", "READY")
        for step in ("accept", "pickup", "deliver"):
            client.post(f"/api/delivery/tasks/{o['id']}/{step}", headers=rider)
    t = client.get("/api/delivery/tasks", headers=rider).json()
    assert (t["delivered_count"], t["earnings"], t["active"]) == (2, 60, [])


def test_rejected_order_not_available(client, customer, burger_owner, rider):
    """Restaurant rejects an order.
    Expected: it never appears in available tasks and cannot be accepted (409)."""
    o = place_order(client, customer)
    advance(client, burger_owner, o["id"], "REJECTED")
    assert client.get("/api/delivery/available", headers=rider).json() == []
    assert client.post(f"/api/delivery/tasks/{o['id']}/accept", headers=rider).status_code == 409


def test_unknown_task(client, rider):
    """Rider accepts task id 999.
    Expected: 404."""
    assert client.post("/api/delivery/tasks/999/accept", headers=rider).status_code == 404


def test_customer_cannot_use_delivery_api(client, customer):
    """A customer calls the delivery API.
    Expected: 403."""
    assert client.get("/api/delivery/available", headers=customer).status_code == 403
