"""FR1: Register, log in and manage profile and addresses (Customer)."""
from conftest import login, register


def test_register_customer_success(client):
    """Register a new customer with valid details.
    Expected: 201 Created, a session token and role 'customer' are returned."""
    r = client.post("/api/auth/register", json={
        "name": "Abhinandan Das", "email": "abhi@test.com", "phone": "9123456789",
        "password": "secret123"})
    assert r.status_code == 201
    body = r.json()
    assert body["token"] and body["user"]["role"] == "customer"
    assert body["user"]["email"] == "abhi@test.com"


def test_register_duplicate_email_rejected(client):
    """Register with an email that already exists (different letter case).
    Expected: 409 Conflict 'account already exists'."""
    r = client.post("/api/auth/register", json={
        "name": "Dup", "email": "Customer@Food.com", "phone": "9123456789", "password": "secret123"})
    assert r.status_code == 409
    assert "already exists" in r.json()["detail"]


def test_register_invalid_email(client):
    """Register with a malformed email address.
    Expected: 422 validation error."""
    r = client.post("/api/auth/register", json={
        "name": "Bad", "email": "not-an-email", "phone": "9123456789", "password": "secret123"})
    assert r.status_code == 422


def test_register_invalid_phone(client):
    """Register with a phone number that is not a 10-digit Indian mobile.
    Expected: 422 validation error."""
    for phone in ("12345", "1234567890", "98765432101", "98765abcde"):
        r = client.post("/api/auth/register", json={
            "name": "Bad", "email": f"p{phone}@t.com", "phone": phone, "password": "secret123"})
        assert r.status_code == 422, phone


def test_register_short_password(client):
    """Register with a password shorter than 6 characters.
    Expected: 422 validation error."""
    r = client.post("/api/auth/register", json={
        "name": "Bad", "email": "short@t.com", "phone": "9123456789", "password": "123"})
    assert r.status_code == 422


def test_register_cannot_self_assign_admin(client):
    """Try to register with role 'admin'.
    Expected: 422, public sign-up allows only customer / restaurant / delivery."""
    r = client.post("/api/auth/register", json={
        "name": "Hacker", "email": "h@t.com", "phone": "9123456789", "password": "secret123", "role": "admin"})
    assert r.status_code == 422


def test_register_restaurant_requires_name(client):
    """Register a restaurant owner without a restaurant name.
    Expected: 400 'Restaurant name is required'."""
    r = client.post("/api/auth/register", json={
        "name": "Owner", "email": "o@t.com", "phone": "9123456789", "password": "secret123",
        "role": "restaurant"})
    assert r.status_code == 400


def test_register_restaurant_creates_listing(client):
    """Register a restaurant owner with restaurant details.
    Expected: 201, the user has a restaurant_id and the restaurant appears in the public list."""
    _, user = register(client, "newrest@t.com", role="restaurant",
                       restaurant_name="Kolkata Rolls", cuisine="Street Food", area="Park Street")
    assert user["restaurant_id"]
    names = [r["name"] for r in client.get("/api/restaurants").json()]
    assert "Kolkata Rolls" in names


def test_login_success(client):
    """Log in with correct demo credentials.
    Expected: 200 with token and user details."""
    r = client.post("/api/auth/login", json={"email": "customer@food.com", "password": "password123"})
    assert r.status_code == 200
    assert r.json()["user"]["name"] == "Riya Sen"


def test_login_wrong_password(client):
    """Log in with a wrong password.
    Expected: 401 'Incorrect email or password'."""
    r = client.post("/api/auth/login", json={"email": "customer@food.com", "password": "wrong"})
    assert r.status_code == 401


def test_login_unknown_email(client):
    """Log in with an email that is not registered.
    Expected: 401, same message as a wrong password (no user enumeration)."""
    r = client.post("/api/auth/login", json={"email": "ghost@food.com", "password": "password123"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Incorrect email or password"


def test_password_is_hashed_in_database(client, db):
    """Check how the password is stored in the users table.
    Expected: a PBKDF2 hash is stored, never the plain password (NFR Security)."""
    client.post("/api/auth/register", json={
        "name": "Hash", "email": "hash@t.com", "phone": "9123456789", "password": "MyPlainPass1"})
    stored = db.execute("SELECT password_hash FROM users WHERE email='hash@t.com'").fetchone()[0]
    assert stored.startswith("pbkdf2_sha256$") and "MyPlainPass1" not in stored


def test_protected_endpoint_requires_token(client):
    """Call /api/auth/me without a token and with a fake token.
    Expected: 401 in both cases."""
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer fake"}).status_code == 401


def test_logout_invalidates_token(client, customer):
    """Log out, then reuse the same token.
    Expected: logout 200, then the old token gets 401."""
    assert client.post("/api/auth/logout", headers=customer).status_code == 200
    assert client.get("/api/auth/me", headers=customer).status_code == 401


def test_update_profile(client, customer):
    """Update name and phone from the profile page.
    Expected: 200 and /me returns the new values."""
    r = client.put("/api/auth/me", json={"name": "Riya S", "phone": "9876500000"}, headers=customer)
    assert r.status_code == 200
    me = client.get("/api/auth/me", headers=customer).json()
    assert (me["name"], me["phone"]) == ("Riya S", "9876500000")


def test_update_profile_invalid(client, customer):
    """Update profile with an invalid phone, and with an empty body.
    Expected: 422 for the bad phone, 400 'Nothing to update' for the empty body."""
    assert client.put("/api/auth/me", json={"phone": "123"}, headers=customer).status_code == 422
    assert client.put("/api/auth/me", json={}, headers=customer).status_code == 400


def test_add_address_and_default_switch(client, customer):
    """Add a new address marked as default.
    Expected: 201, the new address becomes default and the old one is no longer default."""
    r = client.post("/api/auth/addresses", json={
        "label": "Work", "line": "Techno Main, EM 4/1, Sector V", "city": "Kolkata",
        "pincode": "700091", "is_default": True}, headers=customer)
    assert r.status_code == 201 and r.json()["is_default"]
    addrs = client.get("/api/auth/addresses", headers=customer).json()
    assert [a["is_default"] for a in addrs].count(True) == 1
    assert next(a for a in addrs if a["id"] == 1)["is_default"] is False


def test_first_address_becomes_default(client):
    """A new customer adds their first address without ticking 'default'.
    Expected: it is saved as the default automatically."""
    headers, _ = register(client, "fresh@t.com")
    r = client.post("/api/auth/addresses", json={
        "label": "Home", "line": "12 Lake Road", "city": "Kolkata", "pincode": "700029"}, headers=headers)
    assert r.json()["is_default"] is True


def test_address_invalid_pincode(client, customer):
    """Add an address with a 5-digit PIN code.
    Expected: 422 validation error."""
    r = client.post("/api/auth/addresses", json={
        "label": "X", "line": "Somewhere 12", "city": "Kolkata", "pincode": "70009"}, headers=customer)
    assert r.status_code == 422


def test_update_and_delete_address(client, customer):
    """Edit the saved address, then add a second one and delete the default.
    Expected: edit saved; after deleting the default the remaining address becomes default."""
    r = client.put("/api/auth/addresses/1", json={
        "label": "Home", "line": "DN-12 updated, Sector V", "city": "Kolkata", "pincode": "700091"}, headers=customer)
    assert r.status_code == 200 and "updated" in r.json()["line"]
    new = client.post("/api/auth/addresses", json={
        "label": "Hostel", "line": "Hostel Block B", "city": "Kolkata", "pincode": "700064"}, headers=customer).json()
    assert client.delete("/api/auth/addresses/1", headers=customer).status_code == 200
    addrs = client.get("/api/auth/addresses", headers=customer).json()
    assert len(addrs) == 1 and addrs[0]["id"] == new["id"] and addrs[0]["is_default"]


def test_cannot_touch_other_users_address(client, other_customer):
    """Another customer tries to edit / delete address id 1 (belongs to the demo customer).
    Expected: 404 for both, the address is unchanged."""
    body = {"label": "Hack", "line": "Hacked line 1", "city": "Kolkata", "pincode": "700091"}
    assert client.put("/api/auth/addresses/1", json=body, headers=other_customer).status_code == 404
    assert client.delete("/api/auth/addresses/1", headers=other_customer).status_code == 404


def test_addresses_only_for_customers(client, owner):
    """A restaurant owner calls the address API.
    Expected: 403 Forbidden."""
    assert client.get("/api/auth/addresses", headers=owner).status_code == 403


def test_login_email_is_case_insensitive(client):
    """Log in using upper-case letters in the email.
    Expected: 200, emails are matched case-insensitively."""
    assert login(client, "CUSTOMER@FOOD.COM")
