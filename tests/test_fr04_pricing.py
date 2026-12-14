"""FR4: View delivery fee, estimated time and total before checkout (Customer).
Tests 1-4 mirror the report's TC7-TC10."""
from app import pricing
from conftest import BURGER, FRIES


def _cart(client, h):
    client.post("/api/cart/items", json={"menu_item_id": BURGER}, headers=h)
    return client.post("/api/cart/items", json={"menu_item_id": FRIES}, headers=h).json()


def test_delivery_fee_visible(client, customer):
    """(Report TC7) Open the cart with Burger + Fries.
    Expected: delivery fee Rs 30 shown before checkout."""
    assert _cart(client, customer)["delivery_fee"] == 30


def test_total_includes_fee(client, customer):
    """(Report TC8) Check the cart total.
    Expected: total Rs 328 = subtotal 298 + fee 30."""
    c = _cart(client, customer)
    assert (c["subtotal"], c["total"]) == (298, 328)


def test_eta_estimate(client, customer):
    """(Report TC9) Check the estimated delivery time for 2 items.
    Expected: 26 minutes."""
    assert _cart(client, customer)["eta_minutes"] == 26


def test_empty_cart_has_no_fee(client, customer):
    """(Report TC10) Open an empty cart.
    Expected: no fee, no ETA, total 0."""
    c = client.get("/api/cart", headers=customer).json()
    assert (c["delivery_fee"], c["eta_minutes"], c["total"]) == (0, 0, 0)


def test_eta_scales_with_quantity(client, customer):
    """Put 5 items in the cart (Burger x3, Fries x2).
    Expected: ETA = 25 + 4 = 29 minutes, total = 3*199 + 2*99 + 30 = 825."""
    client.post("/api/cart/items", json={"menu_item_id": BURGER, "qty": 3}, headers=customer)
    c = client.post("/api/cart/items", json={"menu_item_id": FRIES, "qty": 2}, headers=customer).json()
    assert (c["eta_minutes"], c["total"]) == (29, 825)


def test_cart_uses_latest_menu_price(client, customer, burger_owner):
    """Owner changes the Burger price to 210 while it is in the customer's cart.
    Expected: the cart shows the new price (prices always read from the DB)."""
    _cart(client, customer)
    client.put(f"/api/owner/menu/{BURGER}", json={"price": 210}, headers=burger_owner)
    assert client.get("/api/cart", headers=customer).json()["subtotal"] == 309


def test_pricing_unit_rules():
    """Unit test of the pricing module (no API).
    Expected: fee 30 only for a non-empty cart; ETA 25 + 1 per extra item; totals rounded to 2 dp."""
    assert pricing.delivery_fee(0) == 0 and pricing.delivery_fee(1) == 30
    assert pricing.eta_minutes(0) == 0 and pricing.eta_minutes(1) == 25 and pricing.eta_minutes(10) == 34
    s = pricing.summarize([(99.99, 3)])
    assert s == {"item_count": 3, "subtotal": 299.97, "delivery_fee": 30, "eta_minutes": 27, "total": 329.97}
