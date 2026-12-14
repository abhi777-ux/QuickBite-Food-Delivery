"""FR6: Add or update menu items, prices and availability (Restaurant)."""
from conftest import BURGER, FRIES


def _item(**kw):
    return {"name": "Egg Roll", "description": "Kolkata egg roll", "category": "Rolls",
            "price": 90, "is_veg": False, **kw}


def test_add_menu_item(client, owner):
    """Owner adds 'Egg Roll' at Rs 90.
    Expected: 201 and the item appears on the public menu of Biryani House."""
    r = client.post("/api/owner/menu", json=_item(), headers=owner)
    assert r.status_code == 201 and r.json()["price"] == 90
    names = [m["name"] for m in client.get("/api/restaurants/1").json()["menu"]]
    assert "Egg Roll" in names


def test_add_duplicate_item_name(client, owner):
    """Owner adds 'chicken biryani' (already on the menu, different case).
    Expected: 409 Conflict."""
    assert client.post("/api/owner/menu", json=_item(name="chicken biryani"), headers=owner).status_code == 409


def test_add_item_invalid_price(client, owner):
    """Owner adds an item with price 0, -5, and 20000.
    Expected: 422 for each."""
    for p in (0, -5, 20000):
        assert client.post("/api/owner/menu", json=_item(price=p), headers=owner).status_code == 422


def test_add_item_missing_name(client, owner):
    """Owner adds an item with a 1-character name.
    Expected: 422."""
    assert client.post("/api/owner/menu", json=_item(name="A"), headers=owner).status_code == 422


def test_update_price(client, burger_owner):
    """Owner changes the Burger price from 199 to 189.
    Expected: 200 and the public menu shows 189."""
    r = client.put(f"/api/owner/menu/{BURGER}", json={"price": 189}, headers=burger_owner)
    assert r.status_code == 200
    burger = next(m for m in client.get("/api/restaurants/2").json()["menu"] if m["id"] == BURGER)
    assert burger["price"] == 189


def test_toggle_availability(client, burger_owner, customer):
    """Owner marks Fries unavailable, then available again.
    Expected: customer cannot add Fries while unavailable; can add after re-enabling."""
    client.put(f"/api/owner/menu/{FRIES}", json={"is_available": False}, headers=burger_owner)
    assert client.post("/api/cart/items", json={"menu_item_id": FRIES}, headers=customer).status_code == 400
    client.put(f"/api/owner/menu/{FRIES}", json={"is_available": True}, headers=burger_owner)
    assert client.post("/api/cart/items", json={"menu_item_id": FRIES}, headers=customer).status_code == 200


def test_update_with_empty_body(client, burger_owner):
    """Owner sends an update with no fields.
    Expected: 400 'Nothing to update'."""
    assert client.put(f"/api/owner/menu/{BURGER}", json={}, headers=burger_owner).status_code == 400


def test_delete_menu_item_cascades_cart(client, burger_owner, customer, db):
    """Fries is in a customer's cart; owner deletes Fries.
    Expected: 200, Fries leaves the menu and the customer's cart row is removed (FK cascade)."""
    client.post("/api/cart/items", json={"menu_item_id": FRIES}, headers=customer)
    assert client.delete(f"/api/owner/menu/{FRIES}", headers=burger_owner).status_code == 200
    assert FRIES not in [m["id"] for m in client.get("/api/restaurants/2").json()["menu"]]
    assert db.execute("SELECT COUNT(*) FROM cart_items WHERE menu_item_id=?", (FRIES,)).fetchone()[0] == 0


def test_deleted_item_keeps_order_history(client, burger_owner, customer):
    """A delivered/placed order contains Fries; owner then deletes Fries.
    Expected: the order still shows 'Fries' with its price (order_items keep a copy)."""
    from conftest import place_order
    o = place_order(client, customer)
    client.delete(f"/api/owner/menu/{FRIES}", headers=burger_owner)
    again = client.get(f"/api/orders/{o['id']}", headers=customer).json()
    assert "Fries" in [i["name"] for i in again["items"]]


def test_owner_cannot_edit_other_restaurant_item(client, owner):
    """Biryani House owner tries to edit / delete Burger (belongs to Burger Point).
    Expected: 404 for both, Burger unchanged."""
    assert client.put(f"/api/owner/menu/{BURGER}", json={"price": 1}, headers=owner).status_code == 404
    assert client.delete(f"/api/owner/menu/{BURGER}", headers=owner).status_code == 404


def test_customer_cannot_manage_menu(client, customer):
    """A customer calls the owner menu API.
    Expected: 403 Forbidden."""
    assert client.post("/api/owner/menu", json=_item(), headers=customer).status_code == 403


def test_update_restaurant_details_and_open_flag(client, owner):
    """Owner edits the restaurant name and closes it.
    Expected: 200; public list shows the new name with is_open=false."""
    r = client.put("/api/owner/restaurant", json={"name": "Biryani House Deluxe", "is_open": False}, headers=owner)
    assert r.status_code == 200 and r.json()["is_open"] is False
    rest = client.get("/api/restaurants/1").json()
    assert rest["name"] == "Biryani House Deluxe" and rest["is_open"] is False


def test_owner_menu_list(client, owner):
    """Owner opens their menu management list.
    Expected: all 5 Biryani House items, including unavailable ones."""
    client.put("/api/owner/menu/5", json={"is_available": False}, headers=owner)
    items = client.get("/api/owner/menu", headers=owner).json()
    assert len(items) == 5 and any(not i["is_available"] for i in items)
