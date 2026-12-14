"""FR2: Search and browse restaurants and menus (Customer)."""
from conftest import register


def test_list_all_restaurants(client):
    """Open the home page restaurant list without logging in.
    Expected: 200 and the 3 seeded restaurants are listed."""
    r = client.get("/api/restaurants")
    assert r.status_code == 200
    assert {x["name"] for x in r.json()} == {"Biryani House", "Burger Point", "Green Bowl"}


def test_search_by_restaurant_name_case_insensitive(client):
    """Search 'BIRYANI house'.
    Expected: only Biryani House is returned."""
    r = client.get("/api/restaurants", params={"q": "BIRYANI house"}).json()
    assert [x["name"] for x in r] == ["Biryani House"]


def test_search_by_dish_name(client):
    """Search for a dish, 'fries'.
    Expected: Burger Point (which serves Fries) is returned."""
    r = client.get("/api/restaurants", params={"q": "fries"}).json()
    assert [x["name"] for x in r] == ["Burger Point"]


def test_search_by_area(client):
    """Search by area 'New Town'.
    Expected: Burger Point is returned."""
    r = client.get("/api/restaurants", params={"q": "new town"}).json()
    assert [x["name"] for x in r] == ["Burger Point"]


def test_filter_by_cuisine(client):
    """Filter by cuisine 'Healthy'.
    Expected: only Green Bowl."""
    r = client.get("/api/restaurants", params={"cuisine": "Healthy"}).json()
    assert [x["name"] for x in r] == ["Green Bowl"]


def test_search_no_results(client):
    """Search for something that does not exist ('pizza').
    Expected: 200 with an empty list."""
    assert client.get("/api/restaurants", params={"q": "pizza"}).json() == []


def test_search_injection_string_is_harmless(client):
    """Search with a SQL-injection style string.
    Expected: 200, empty list, tables still intact (parameterised queries)."""
    r = client.get("/api/restaurants", params={"q": "' OR 1=1; DROP TABLE users; --"})
    assert r.status_code == 200 and r.json() == []
    assert len(client.get("/api/restaurants").json()) == 3


def test_veg_only_filter(client):
    """Create a restaurant whose menu is only non-veg, then filter veg_only.
    Expected: that restaurant is excluded; the 3 seeded ones remain."""
    headers, _ = register(client, "meat@t.com", role="restaurant", restaurant_name="Kebab Corner")
    client.post("/api/owner/menu", json={"name": "Seekh Kebab", "price": 180, "is_veg": False}, headers=headers)
    names = [x["name"] for x in client.get("/api/restaurants", params={"veg_only": "true"}).json()]
    assert "Kebab Corner" not in names and len(names) == 3


def test_cuisine_list(client):
    """Fetch the cuisine filter options.
    Expected: distinct cuisines of active restaurants, sorted."""
    assert client.get("/api/restaurants/cuisines").json() == ["Fast Food", "Healthy", "Mughlai"]


def test_view_menu(client):
    """Open restaurant 2 (Burger Point).
    Expected: 200 with its 4 menu items, prices and veg flags."""
    r = client.get("/api/restaurants/2")
    assert r.status_code == 200
    menu = {m["name"]: m for m in r.json()["menu"]}
    assert len(menu) == 4 and menu["Burger"]["price"] == 199 and menu["Burger"]["is_veg"] is True


def test_view_unknown_restaurant(client):
    """Open a restaurant id that does not exist.
    Expected: 404 Not Found."""
    assert client.get("/api/restaurants/999").status_code == 404


def test_unavailable_item_flagged(client, burger_owner):
    """Owner marks Fries unavailable, customer views the menu.
    Expected: Fries is shown with is_available=false and item_count drops to 3."""
    client.put("/api/owner/menu/8", json={"is_available": False}, headers=burger_owner)
    r = client.get("/api/restaurants/2").json()
    assert next(m for m in r["menu"] if m["name"] == "Fries")["is_available"] is False
    assert r["item_count"] == 3


def test_closed_restaurant_listed_last_as_closed(client, owner):
    """Owner closes Biryani House.
    Expected: it is still listed but with is_open=false, after the open ones."""
    client.put("/api/owner/restaurant", json={"is_open": False}, headers=owner)
    rows = client.get("/api/restaurants").json()
    assert rows[-1]["name"] == "Biryani House" and rows[-1]["is_open"] is False
