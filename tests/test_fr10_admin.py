"""FR10: Manage users, restaurants and complaints (Admin)."""
from conftest import login, place_order


def test_admin_dashboard_stats(client, admin, customer):
    """Admin opens the dashboard after one UPI order.
    Expected: counts for users (6), restaurants (3), orders (1) and paid revenue Rs 328."""
    place_order(client, customer, method="UPI", upi_id="riya@okaxis")
    s = client.get("/api/admin/stats", headers=admin).json()
    assert (s["users"], s["restaurants"], s["orders"], s["revenue"]) == (6, 3, 1, 328)


def test_list_users_and_filter(client, admin):
    """Admin lists all users, then only delivery partners.
    Expected: 6 users; filter returns just Rahul Das."""
    assert len(client.get("/api/admin/users", headers=admin).json()) == 6
    riders = client.get("/api/admin/users", params={"role": "delivery"}, headers=admin).json()
    assert [u["name"] for u in riders] == ["Rahul Das"]


def test_deactivate_user_blocks_login_and_session(client, admin, customer):
    """Admin deactivates the demo customer (user id 2).
    Expected: their current token stops working (401) and new login is refused (403)."""
    assert client.patch("/api/admin/users/2/active", json={"is_active": False}, headers=admin).status_code == 200
    assert client.get("/api/auth/me", headers=customer).status_code == 401
    r = client.post("/api/auth/login", json={"email": "customer@food.com", "password": "password123"})
    assert r.status_code == 403


def test_reactivate_user(client, admin):
    """Admin deactivates and then reactivates the customer.
    Expected: the customer can log in again."""
    client.patch("/api/admin/users/2/active", json={"is_active": False}, headers=admin)
    client.patch("/api/admin/users/2/active", json={"is_active": True}, headers=admin)
    assert login(client, "customer@food.com")


def test_admin_cannot_deactivate_self(client, admin):
    """Admin tries to deactivate their own account (id 1).
    Expected: 400."""
    assert client.patch("/api/admin/users/1/active", json={"is_active": False}, headers=admin).status_code == 400


def test_deactivate_unknown_user(client, admin):
    """Admin deactivates user id 999.
    Expected: 404."""
    assert client.patch("/api/admin/users/999/active", json={"is_active": False}, headers=admin).status_code == 404


def test_deactivate_restaurant_hides_it(client, admin, burger_owner):
    """Admin deactivates Burger Point, then reactivates it.
    Expected: hidden from the public list and menu (404) while inactive; owner notified; visible again after."""
    client.patch("/api/admin/restaurants/2/active", json={"is_active": False}, headers=admin)
    assert "Burger Point" not in [r["name"] for r in client.get("/api/restaurants").json()]
    assert client.get("/api/restaurants/2").status_code == 404
    msgs = [n["message"] for n in client.get("/api/notifications", headers=burger_owner).json()["items"]]
    assert any("deactivated" in m for m in msgs)
    client.patch("/api/admin/restaurants/2/active", json={"is_active": True}, headers=admin)
    assert client.get("/api/restaurants/2").status_code == 200


def test_admin_restaurant_list(client, admin):
    """Admin opens the restaurant list.
    Expected: all 3 restaurants with owner email and menu counts."""
    rows = client.get("/api/admin/restaurants", headers=admin).json()
    assert len(rows) == 3 and rows[0]["owner_email"] == "biryani@food.com" and rows[0]["item_count"] == 5


def test_complaint_lifecycle(client, admin, customer):
    """Customer raises a complaint on an order; admin resolves it.
    Expected: complaint OPEN -> RESOLVED with the response; admin notified on creation, customer on resolution."""
    o = place_order(client, customer)
    r = client.post("/api/complaints", json={"order_id": o["id"], "subject": "Cold food",
                                             "description": "The fries arrived cold and soggy."}, headers=customer)
    assert r.status_code == 201 and r.json()["status"] == "OPEN"
    cid = r.json()["id"]
    assert any("Cold food" in n["message"] for n in client.get("/api/notifications", headers=admin).json()["items"])
    assert client.get("/api/admin/complaints", headers=admin).json()[0]["id"] == cid
    r = client.patch(f"/api/admin/complaints/{cid}/resolve", json={"response": "Sorry! Refund issued."}, headers=admin)
    assert r.status_code == 200 and r.json()["status"] == "RESOLVED"
    mine = client.get("/api/complaints", headers=customer).json()[0]
    assert mine["admin_response"] == "Sorry! Refund issued."
    assert any("resolved" in n["message"] for n in client.get("/api/notifications", headers=customer).json()["items"])


def test_resolve_twice_rejected(client, admin, customer):
    """Admin resolves the same complaint twice.
    Expected: second attempt 409."""
    cid = client.post("/api/complaints", json={"subject": "App issue", "description": "The page did not load once."},
                      headers=customer).json()["id"]
    client.patch(f"/api/admin/complaints/{cid}/resolve", json={"response": "Fixed"}, headers=admin)
    assert client.patch(f"/api/admin/complaints/{cid}/resolve", json={"response": "Again"}, headers=admin).status_code == 409


def test_complaint_validation(client, customer, other_customer):
    """Complaint with a too-short description; complaint on someone else's order.
    Expected: 422 for the short text; 404 for the other customer's order."""
    assert client.post("/api/complaints", json={"subject": "Bad", "description": "short"},
                       headers=customer).status_code == 422
    o = place_order(client, customer)
    assert client.post("/api/complaints", json={"order_id": o["id"], "subject": "Not mine",
                                                "description": "Trying someone else's order"},
                       headers=other_customer).status_code == 404


def test_admin_endpoints_forbidden_for_others(client, customer, owner, rider):
    """Customer, restaurant owner and rider call /api/admin/users.
    Expected: 403 for all three; 401 without login."""
    for h in (customer, owner, rider):
        assert client.get("/api/admin/users", headers=h).status_code == 403
    assert client.get("/api/admin/users").status_code == 401
