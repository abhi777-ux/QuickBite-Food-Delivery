"""Shared pytest fixtures.

Every test gets its own fresh SQLite file (with the demo seed data), so tests
are independent and never touch the real food_delivery.db.

Seed reference (ids are stable because each test starts from an empty DB):
  Restaurants: 1 Biryani House, 2 Burger Point, 3 Green Bowl
  Menu items:  1 Chicken Biryani 249, 2 Mutton Biryani 349, 3 Veg Biryani 199,
               4 Chicken Chaap 229, 5 Firni 79,
               6 Burger 199, 7 Chicken Burger 229, 8 Fries 99, 9 Cold Coffee 119,
               10 Paneer Salad Bowl 259, 11 Chicken Salad Bowl 289, 12 Fresh Lime Soda 69
  Customer address id 1 belongs to customer@food.com
"""
import sqlite3
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

PASSWORD = "password123"
BURGER, CHICKEN_BURGER, FRIES = 6, 7, 8
CHICKEN_BIRYANI = 1


@pytest.fixture()
def db_path(tmp_path, monkeypatch):
    path = tmp_path / "test_food_delivery.db"
    monkeypatch.setenv("FD_DB_PATH", str(path))
    return path


@pytest.fixture()
def client(db_path):
    from app.main import app
    with TestClient(app) as c:   # runs the lifespan -> init_db() creates tables + seed
        yield c


@pytest.fixture()
def db(client, db_path):
    """Direct SQLite connection to verify what the API actually stored."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    yield conn
    conn.close()


def login(client, email, password=PASSWORD):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


@pytest.fixture()
def customer(client):
    return login(client, "customer@food.com")


@pytest.fixture()
def owner(client):          # owns Biryani House (restaurant 1)
    return login(client, "biryani@food.com")


@pytest.fixture()
def burger_owner(client):   # owns Burger Point (restaurant 2)
    return login(client, "burger@food.com")


@pytest.fixture()
def rider(client):
    return login(client, "delivery@food.com")


@pytest.fixture()
def admin(client):
    return login(client, "admin@food.com")


def register(client, email, role="customer", **extra):
    body = {"name": "Test User", "email": email, "phone": "9876543210",
            "password": "secret123", "role": role, **extra}
    r = client.post("/api/auth/register", json=body)
    assert r.status_code == 201, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}, r.json()["user"]


@pytest.fixture()
def second_rider(client):
    headers, _ = register(client, "rider2@food.com", role="delivery")
    return headers


@pytest.fixture()
def other_customer(client):
    headers, _ = register(client, "other@food.com")
    return headers


def place_order(client, headers, items=((BURGER, 1), (FRIES, 1)), method="COD", **pay):
    client.delete("/api/cart", headers=headers)
    for item_id, qty in items:
        r = client.post("/api/cart/items", json={"menu_item_id": item_id, "qty": qty}, headers=headers)
        assert r.status_code == 200, r.text
    r = client.post("/api/orders/checkout",
                    json={"address_id": 1, "payment_method": method, **pay}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def advance(client, owner_headers, order_id, *statuses):
    for s in statuses:
        r = client.patch(f"/api/owner/orders/{order_id}/status", json={"status": s}, headers=owner_headers)
        assert r.status_code == 200, r.text
