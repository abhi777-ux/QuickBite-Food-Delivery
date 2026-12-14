"""FR9: Track order status and receive notifications (Customer)."""
from conftest import advance, place_order


def test_track_order_timeline(client, customer, burger_owner):
    """Customer opens the order after the restaurant accepts and starts preparing.
    Expected: status PREPARING and a timeline PLACED -> ACCEPTED -> PREPARING with timestamps."""
    o = place_order(client, customer)
    advance(client, burger_owner, o["id"], "ACCEPTED", "PREPARING")
    d = client.get(f"/api/orders/{o['id']}", headers=customer).json()
    assert d["status"] == "PREPARING" and d["status_label"] == "Being prepared"
    assert [e["status"] for e in d["events"]] == ["PLACED", "ACCEPTED", "PREPARING"]
    assert all(e["created_at"] for e in d["events"])


def test_order_history_newest_first(client, customer):
    """Customer places two orders and opens 'My orders'.
    Expected: both listed, newest first."""
    a = place_order(client, customer)
    b = place_order(client, customer)
    assert [o["id"] for o in client.get("/api/orders", headers=customer).json()] == [b["id"], a["id"]]


def test_cannot_track_someone_elses_order(client, customer, other_customer):
    """Another customer opens the demo customer's order.
    Expected: 404 (order details are private)."""
    o = place_order(client, customer)
    assert client.get(f"/api/orders/{o['id']}", headers=other_customer).status_code == 404


def test_notifications_for_each_stage(client, customer, burger_owner, rider):
    """Run an order all the way to delivery.
    Expected: the customer gets 7 notifications (placed, accepted, preparing, ready, rider assigned, out for delivery, delivered)."""
    o = place_order(client, customer)
    advance(client, burger_owner, o["id"], "ACCEPTED", "PREPARING", "READY")
    for step in ("accept", "pickup", "deliver"):
        client.post(f"/api/delivery/tasks/{o['id']}/{step}", headers=rider)
    data = client.get("/api/notifications", headers=customer).json()
    assert data["unread"] == 7 and len(data["items"]) == 7
    assert "delivered" in data["items"][0]["message"]


def test_mark_notification_read(client, customer):
    """Mark one notification read, then mark all read.
    Expected: unread count goes 1 -> 0."""
    place_order(client, customer)
    data = client.get("/api/notifications", headers=customer).json()
    assert data["unread"] == 1
    assert client.post(f"/api/notifications/{data['items'][0]['id']}/read", headers=customer).status_code == 200
    assert client.get("/api/notifications", headers=customer).json()["unread"] == 0
    place_order(client, customer)
    client.post("/api/notifications/read-all", headers=customer)
    assert client.get("/api/notifications", headers=customer).json()["unread"] == 0


def test_cannot_read_other_users_notification(client, customer, other_customer):
    """Another user marks the customer's notification as read.
    Expected: 404, and it stays unread for the owner."""
    place_order(client, customer)
    nid = client.get("/api/notifications", headers=customer).json()["items"][0]["id"]
    assert client.post(f"/api/notifications/{nid}/read", headers=other_customer).status_code == 404
    assert client.get("/api/notifications", headers=customer).json()["unread"] == 1


def test_assigned_rider_and_admin_can_view_order(client, customer, burger_owner, rider, admin):
    """The assigned delivery partner and the admin open the order detail.
    Expected: 200 for both."""
    o = place_order(client, customer)
    advance(client, burger_owner, o["id"], "ACCEPTED")
    client.post(f"/api/delivery/tasks/{o['id']}/accept", headers=rider)
    assert client.get(f"/api/orders/{o['id']}", headers=rider).status_code == 200
    assert client.get(f"/api/orders/{o['id']}", headers=admin).status_code == 200
