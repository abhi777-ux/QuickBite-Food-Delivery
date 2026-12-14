"""System / integration tests: database connection, schema, frontend-backend wiring, end-to-end flow."""
import re
import sqlite3
from pathlib import Path

import pytest

from app.database import init_db
from conftest import advance, login, register

STATIC = Path(__file__).resolve().parent.parent / "static"
PAGES = ["index.html", "login.html", "restaurant.html", "cart.html", "orders.html",
         "profile.html", "owner.html", "delivery.html", "admin.html"]


def test_health_check_reports_db(client, db_path):
    """Call /api/health.
    Expected: status ok and the database path in use."""
    r = client.get("/api/health").json()
    assert r == {"status": "ok", "database": str(db_path)}


def test_schema_has_all_tables(db):
    """Inspect sqlite_master after start-up.
    Expected: all 12 application tables exist."""
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"users", "sessions", "addresses", "restaurants", "menu_items", "cart_items", "orders",
            "order_items", "order_events", "payments", "notifications", "complaints"} <= tables


def test_foreign_keys_enforced(client):
    """Open a connection the way the app does and insert a cart row for a missing user.
    Expected: sqlite3.IntegrityError (PRAGMA foreign_keys is ON)."""
    from app.database import connect
    conn = connect()
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO cart_items (user_id, menu_item_id, qty) VALUES (999, 1, 1)")
    finally:
        conn.close()


def test_check_constraints_enforced(client):
    """Write a menu item with price 0 and an order with an unknown status directly in SQL.
    Expected: both rejected by CHECK constraints."""
    from app.database import connect
    conn = connect()
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO menu_items (restaurant_id, name, price) VALUES (1, 'Free', 0)")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO orders (customer_id, restaurant_id, delivery_address, subtotal, delivery_fee,"
                         " total, eta_minutes, status, payment_method, payment_status)"
                         " VALUES (2,1,'x',1,0,1,25,'LOST','COD','PENDING')")
    finally:
        conn.close()


def test_init_db_is_idempotent(client, db_path, db):
    """Run init_db() again on an existing database (as happens on every restart).
    Expected: no error and no duplicate seed data."""
    init_db(str(db_path))
    init_db(str(db_path))
    assert db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 6
    assert db.execute("SELECT COUNT(*) FROM restaurants").fetchone()[0] == 3


def test_data_survives_restart(db_path):
    """Register a user, stop the app, start it again on the same DB file.
    Expected: the user can still log in (data is persisted in SQLite)."""
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as c:
        register(c, "persist@t.com")
    with TestClient(app) as c:
        assert login(c, "persist@t.com", "secret123")


@pytest.mark.parametrize("page", PAGES)
def test_frontend_pages_served(client, page):
    """Request each HTML page from the running server.
    Expected: 200, HTML content, and the page loads the shared /js/api.js and /css/style.css."""
    r = client.get("/" + page)
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assert '/js/api.js' in r.text and '/css/style.css' in r.text


def test_root_serves_home_and_assets(client):
    """Request '/', the stylesheet and the shared script.
    Expected: 200 for all three with the right content types."""
    assert "QuickBite" in client.get("/").text
    assert "text/css" in client.get("/css/style.css").headers["content-type"]
    assert "javascript" in client.get("/js/api.js").headers["content-type"]


def test_every_frontend_api_call_has_a_backend_route(client):
    """Scan all HTML/JS files for '/api/...' URLs and compare with the FastAPI routes.
    Expected: every URL the frontend calls matches a real backend route (no broken links)."""
    from app.main import app
    api_paths = list(app.openapi()["paths"])
    routes = [re.sub(r"\{[^}]+\}", "[^/]+", p) for p in api_paths if p.startswith("/api")]
    patterns = [re.compile("^" + p + "$") for p in routes]
    text = "\n".join(p.read_text(encoding="utf-8") for p in STATIC.rglob("*") if p.suffix in (".html", ".js"))
    urls = set()
    for raw in re.findall(r"""[`"'](/api/[^`"'?\s]*)""", text):
        url = re.sub(r"\$\{[^}]+\}", "1", raw).rstrip("/")
        urls.add(url)
    assert urls, "no API calls found in frontend"
    # URLs that end in a path prefix built in JS (e.g. '/api/admin/' + ...) are checked by prefix
    missing = [u for u in urls if not any(p.match(u) for p in patterns)
               and not any(r.startswith(u + "/") for r in api_paths)]
    assert missing == [], missing


def test_end_to_end_order_flow(client):
    """Full journey: new customer signs up, adds an address, orders from Burger Point with UPI;
    the restaurant accepts and prepares; the rider delivers; the customer files and the admin resolves a complaint.
    Expected: every step succeeds and the order ends DELIVERED and PAID."""
    cust, _ = register(client, "journey@t.com")
    addr = client.post("/api/auth/addresses", json={"label": "Home", "line": "45 Lake Town Road",
                                                    "city": "Kolkata", "pincode": "700089"}, headers=cust).json()
    rest = client.get("/api/restaurants", params={"q": "burger"}).json()[0]
    menu = client.get(f"/api/restaurants/{rest['id']}").json()["menu"]
    burger = next(m for m in menu if m["name"] == "Burger")
    client.post("/api/cart/items", json={"menu_item_id": burger["id"], "qty": 2}, headers=cust)
    cart = client.get("/api/cart", headers=cust).json()
    assert cart["total"] == 2 * 199 + 30
    order = client.post("/api/orders/checkout", json={"address_id": addr["id"], "payment_method": "UPI",
                                                      "upi_id": "journey@okicici"}, headers=cust).json()
    owner = login(client, "burger@food.com")
    advance(client, owner, order["id"], "ACCEPTED", "PREPARING", "READY")
    rider = login(client, "delivery@food.com")
    for step in ("accept", "pickup", "deliver"):
        assert client.post(f"/api/delivery/tasks/{order['id']}/{step}", headers=rider).status_code == 200
    final = client.get(f"/api/orders/{order['id']}", headers=cust).json()
    assert (final["status"], final["payment_status"]) == ("DELIVERED", "PAID")
    cid = client.post("/api/complaints", json={"order_id": order["id"], "subject": "Late",
                                               "description": "Order arrived 10 minutes late."}, headers=cust).json()["id"]
    admin = login(client, "admin@food.com")
    assert client.patch(f"/api/admin/complaints/{cid}/resolve", json={"response": "Noted, thanks"},
                        headers=admin).status_code == 200


def test_unknown_api_route_returns_404(client):
    """Call an API path that does not exist.
    Expected: 404."""
    assert client.get("/api/does-not-exist").status_code == 404
