"""FR3: Add items to a cart, change quantity and remove items (Customer).
Tests 1-6 and 11 mirror the report's TC1-TC6 and TC11, now run against the real API + SQLite."""
from conftest import BURGER, CHICKEN_BIRYANI, FRIES, login


def _setup(client, h):
    client.post("/api/cart/items", json={"menu_item_id": BURGER}, headers=h)
    return client.post("/api/cart/items", json={"menu_item_id": FRIES}, headers=h).json()


def test_add_two_items(client, customer):
    """(Report TC1) Add Burger and Fries to the cart.
    Expected: cart contains 2 items."""
    assert len(_setup(client, customer)["items"]) == 2


def test_add_same_item_twice(client, customer):
    """(Report TC2) Add Burger twice.
    Expected: one cart line with quantity 2."""
    _setup(client, customer)
    cart = client.post("/api/cart/items", json={"menu_item_id": BURGER}, headers=customer).json()
    assert next(i for i in cart["items"] if i["name"] == "Burger")["qty"] == 2


def test_increase_quantity(client, customer):
    """(Report TC3) Set Burger quantity to 2.
    Expected: subtotal becomes Rs 497."""
    _setup(client, customer)
    cart = client.patch(f"/api/cart/items/{BURGER}", json={"qty": 2}, headers=customer).json()
    assert cart["subtotal"] == 497


def test_decrease_quantity(client, customer):
    """(Report TC4) Set Burger quantity to 2, then back to 1.
    Expected: subtotal becomes Rs 298."""
    _setup(client, customer)
    client.patch(f"/api/cart/items/{BURGER}", json={"qty": 2}, headers=customer)
    cart = client.patch(f"/api/cart/items/{BURGER}", json={"qty": 1}, headers=customer).json()
    assert cart["subtotal"] == 298


def test_zero_quantity_removes_item(client, customer):
    """(Report TC5) Set Fries quantity to 0.
    Expected: Fries is removed from the cart."""
    _setup(client, customer)
    cart = client.patch(f"/api/cart/items/{FRIES}", json={"qty": 0}, headers=customer).json()
    assert "Fries" not in [i["name"] for i in cart["items"]]


def test_remove_item(client, customer):
    """(Report TC6) Remove Fries with the Remove button.
    Expected: subtotal Rs 199."""
    _setup(client, customer)
    cart = client.delete(f"/api/cart/items/{FRIES}", headers=customer).json()
    assert cart["subtotal"] == 199


def test_negative_quantity_rejected(client, customer):
    """(Report TC11) Set Burger quantity to -1.
    Expected: 422 validation error, cart unchanged."""
    _setup(client, customer)
    assert client.patch(f"/api/cart/items/{BURGER}", json={"qty": -1}, headers=customer).status_code == 422
    assert client.get("/api/cart", headers=customer).json()["subtotal"] == 298


def test_quantity_upper_limit(client, customer):
    """Add 21 of one item, and add 15 + 10 of one item.
    Expected: 422 for 21 in one go; 400 when the running total would exceed 20."""
    assert client.post("/api/cart/items", json={"menu_item_id": BURGER, "qty": 21}, headers=customer).status_code == 422
    client.post("/api/cart/items", json={"menu_item_id": BURGER, "qty": 15}, headers=customer)
    assert client.post("/api/cart/items", json={"menu_item_id": BURGER, "qty": 10}, headers=customer).status_code == 400


def test_cart_single_restaurant_rule(client, customer):
    """With Burger Point items in the cart, add Chicken Biryani from Biryani House.
    Expected: 409 asking to clear the cart; after clearing, the add succeeds."""
    _setup(client, customer)
    r = client.post("/api/cart/items", json={"menu_item_id": CHICKEN_BIRYANI}, headers=customer)
    assert r.status_code == 409 and "Burger Point" in r.json()["detail"]
    assert client.delete("/api/cart", headers=customer).json()["items"] == []
    r = client.post("/api/cart/items", json={"menu_item_id": CHICKEN_BIRYANI}, headers=customer)
    assert r.status_code == 200 and r.json()["restaurant"]["name"] == "Biryani House"


def test_add_unavailable_item(client, customer, burger_owner):
    """Owner marks Fries unavailable; customer tries to add Fries.
    Expected: 400 'currently unavailable'."""
    client.put(f"/api/owner/menu/{FRIES}", json={"is_available": False}, headers=burger_owner)
    r = client.post("/api/cart/items", json={"menu_item_id": FRIES}, headers=customer)
    assert r.status_code == 400 and "unavailable" in r.json()["detail"]


def test_add_from_closed_restaurant(client, customer, burger_owner):
    """Burger Point is closed; customer adds a Burger.
    Expected: 400 'closed right now'."""
    client.put("/api/owner/restaurant", json={"is_open": False}, headers=burger_owner)
    r = client.post("/api/cart/items", json={"menu_item_id": BURGER}, headers=customer)
    assert r.status_code == 400 and "closed" in r.json()["detail"]


def test_add_nonexistent_item(client, customer):
    """Add menu item id 9999.
    Expected: 404 'Menu item not found'."""
    assert client.post("/api/cart/items", json={"menu_item_id": 9999}, headers=customer).status_code == 404


def test_update_or_remove_item_not_in_cart(client, customer):
    """Change quantity of / remove an item that is not in the cart.
    Expected: 404 for both."""
    assert client.patch(f"/api/cart/items/{BURGER}", json={"qty": 2}, headers=customer).status_code == 404
    assert client.delete(f"/api/cart/items/{BURGER}", headers=customer).status_code == 404


def test_cart_requires_customer_login(client, owner):
    """Use the cart without logging in, and as a restaurant owner.
    Expected: 401 when not logged in, 403 for the owner."""
    assert client.get("/api/cart").status_code == 401
    assert client.get("/api/cart", headers=owner).status_code == 403


def test_cart_persists_in_database_across_sessions(client, customer, db):
    """Add items, log in again in a new session and open the cart.
    Expected: the same items are there (cart is stored in SQLite, not the browser)."""
    _setup(client, customer)
    again = login(client, "customer@food.com")
    assert client.get("/api/cart", headers=again).json()["item_count"] == 2
    assert db.execute("SELECT COUNT(*) FROM cart_items").fetchone()[0] == 2


def test_carts_are_isolated_per_user(client, customer, other_customer):
    """Customer A adds items; customer B opens their cart.
    Expected: B's cart is empty."""
    _setup(client, customer)
    assert client.get("/api/cart", headers=other_customer).json()["items"] == []
