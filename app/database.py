"""SQLite database layer: connection handling, schema creation and demo seed data.

The database file defaults to ``food_delivery.db`` in the project root.
Set the environment variable ``FD_DB_PATH`` to use a different file
(the test-suite uses this to run every test on a fresh temporary database).
"""
import os
import sqlite3
from pathlib import Path

from .security import hash_password

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = PROJECT_ROOT / "food_delivery.db"


def get_db_path() -> str:
    return os.environ.get("FD_DB_PATH", str(DEFAULT_DB_PATH))


def connect(path: str | None = None) -> sqlite3.Connection:
    """Open a connection with row access by column name and foreign keys enforced."""
    conn = sqlite3.connect(path or get_db_path(), check_same_thread=False, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db():
    """FastAPI dependency: one connection per request.

    Endpoints commit explicitly after a successful write; anything not
    committed (for example when an HTTPException is raised) is rolled back.
    """
    conn = connect()
    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL,
    email         TEXT    NOT NULL UNIQUE,
    phone         TEXT    NOT NULL,
    password_hash TEXT    NOT NULL,
    role          TEXT    NOT NULL CHECK (role IN ('customer','restaurant','delivery','admin')),
    is_active     INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    expires_at TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS addresses (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    label      TEXT    NOT NULL,
    line       TEXT    NOT NULL,
    city       TEXT    NOT NULL,
    pincode    TEXT    NOT NULL,
    is_default INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS restaurants (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id   INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    name       TEXT    NOT NULL,
    cuisine    TEXT    NOT NULL DEFAULT 'Multi-cuisine',
    area       TEXT    NOT NULL DEFAULT '',
    address    TEXT    NOT NULL DEFAULT '',
    is_open    INTEGER NOT NULL DEFAULT 1,
    is_active  INTEGER NOT NULL DEFAULT 1,
    created_at TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS menu_items (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    restaurant_id INTEGER NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    name          TEXT    NOT NULL,
    description   TEXT    NOT NULL DEFAULT '',
    category      TEXT    NOT NULL DEFAULT 'Main',
    price         REAL    NOT NULL CHECK (price > 0),
    is_veg        INTEGER NOT NULL DEFAULT 1,
    is_available  INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS cart_items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    menu_item_id INTEGER NOT NULL REFERENCES menu_items(id) ON DELETE CASCADE,
    qty          INTEGER NOT NULL CHECK (qty > 0),
    UNIQUE (user_id, menu_item_id)
);

CREATE TABLE IF NOT EXISTS orders (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id         INTEGER NOT NULL REFERENCES users(id),
    restaurant_id       INTEGER NOT NULL REFERENCES restaurants(id),
    delivery_partner_id INTEGER REFERENCES users(id),
    delivery_address    TEXT    NOT NULL,
    subtotal            REAL    NOT NULL,
    delivery_fee        REAL    NOT NULL,
    total               REAL    NOT NULL,
    eta_minutes         INTEGER NOT NULL,
    status              TEXT    NOT NULL DEFAULT 'PLACED' CHECK (status IN
                        ('PLACED','ACCEPTED','REJECTED','PREPARING','READY','PICKED_UP','DELIVERED')),
    payment_method      TEXT    NOT NULL CHECK (payment_method IN ('UPI','CARD','COD')),
    payment_status      TEXT    NOT NULL CHECK (payment_status IN ('PAID','PENDING','REFUNDED','CANCELLED')),
    created_at          TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    updated_at          TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS order_items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id     INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    menu_item_id INTEGER REFERENCES menu_items(id) ON DELETE SET NULL,
    name         TEXT    NOT NULL,
    price        REAL    NOT NULL,
    qty          INTEGER NOT NULL CHECK (qty > 0)
);

CREATE TABLE IF NOT EXISTS order_events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id   INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    status     TEXT    NOT NULL,
    created_at TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS payments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id   INTEGER NOT NULL UNIQUE REFERENCES orders(id) ON DELETE CASCADE,
    method     TEXT    NOT NULL,
    amount     REAL    NOT NULL,
    status     TEXT    NOT NULL,
    txn_ref    TEXT,
    detail     TEXT,
    created_at TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS notifications (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    order_id   INTEGER REFERENCES orders(id) ON DELETE CASCADE,
    message    TEXT    NOT NULL,
    is_read    INTEGER NOT NULL DEFAULT 0,
    created_at TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS complaints (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id        INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    order_id       INTEGER REFERENCES orders(id) ON DELETE SET NULL,
    subject        TEXT    NOT NULL,
    description    TEXT    NOT NULL,
    status         TEXT    NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN','RESOLVED')),
    admin_response TEXT,
    created_at     TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    resolved_at    TEXT
);

CREATE INDEX IF NOT EXISTS idx_menu_restaurant   ON menu_items(restaurant_id);
CREATE INDEX IF NOT EXISTS idx_orders_customer   ON orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_orders_restaurant ON orders(restaurant_id);
CREATE INDEX IF NOT EXISTS idx_orders_partner    ON orders(delivery_partner_id);
CREATE INDEX IF NOT EXISTS idx_notif_user        ON notifications(user_id);
"""

# ---------------------------------------------------------------------------
# Demo data (loaded only into an empty database)
# ---------------------------------------------------------------------------
DEMO_PASSWORD = "password123"

DEMO_USERS = [
    # name, email, phone, role
    ("Admin", "admin@food.com", "9000000001", "admin"),
    ("Riya Sen", "customer@food.com", "9000000002", "customer"),
    ("Rahul Das", "delivery@food.com", "9000000003", "delivery"),
    ("Biryani House Owner", "biryani@food.com", "9000000004", "restaurant"),
    ("Burger Point Owner", "burger@food.com", "9000000005", "restaurant"),
    ("Green Bowl Owner", "greenbowl@food.com", "9000000006", "restaurant"),
]

DEMO_RESTAURANTS = {
    "biryani@food.com": ("Biryani House", "Mughlai", "Salt Lake Sector V",
                         "EP Block, Sector V, Salt Lake, Kolkata 700091", [
        ("Chicken Biryani", "Kolkata-style biryani with potato and egg", "Biryani", 249, 0),
        ("Mutton Biryani", "Slow-cooked mutton dum biryani", "Biryani", 349, 0),
        ("Veg Biryani", "Seasonal vegetables and basmati rice", "Biryani", 199, 1),
        ("Chicken Chaap", "Rich Mughlai chaap gravy", "Mains", 229, 0),
        ("Firni", "Chilled rice pudding", "Dessert", 79, 1),
    ]),
    "burger@food.com": ("Burger Point", "Fast Food", "New Town",
                        "Action Area I, New Town, Kolkata 700156", [
        ("Burger", "Classic veg burger", "Burgers", 199, 1),
        ("Chicken Burger", "Crispy chicken patty, mayo, lettuce", "Burgers", 229, 0),
        ("Fries", "Salted french fries", "Sides", 99, 1),
        ("Cold Coffee", "Thick cold coffee", "Beverages", 119, 1),
    ]),
    "greenbowl@food.com": ("Green Bowl", "Healthy", "Bidhannagar",
                           "CK Market, Salt Lake, Kolkata 700091", [
        ("Paneer Salad Bowl", "Grilled paneer, greens and quinoa", "Bowls", 259, 1),
        ("Chicken Salad Bowl", "Grilled chicken, greens and brown rice", "Bowls", 289, 0),
        ("Fresh Lime Soda", "Sweet or salted", "Beverages", 69, 1),
    ]),
}


def init_db(path: str | None = None, seed: bool = True) -> None:
    """Create all tables (idempotent) and load demo data into an empty database."""
    conn = connect(path)
    try:
        conn.executescript(SCHEMA)
        conn.commit()
        if seed and conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            _seed(conn)
            conn.commit()
    finally:
        conn.close()


def _seed(conn: sqlite3.Connection) -> None:
    pw = hash_password(DEMO_PASSWORD)
    ids = {}
    for name, email, phone, role in DEMO_USERS:
        cur = conn.execute(
            "INSERT INTO users (name, email, phone, password_hash, role) VALUES (?,?,?,?,?)",
            (name, email, phone, pw, role),
        )
        ids[email] = cur.lastrowid

    conn.execute(
        "INSERT INTO addresses (user_id, label, line, city, pincode, is_default) VALUES (?,?,?,?,?,1)",
        (ids["customer@food.com"], "Home", "DN-12, Sector V, Salt Lake", "Kolkata", "700091"),
    )

    for email, (rname, cuisine, area, address, items) in DEMO_RESTAURANTS.items():
        cur = conn.execute(
            "INSERT INTO restaurants (owner_id, name, cuisine, area, address) VALUES (?,?,?,?,?)",
            (ids[email], rname, cuisine, area, address),
        )
        rid = cur.lastrowid
        conn.executemany(
            "INSERT INTO menu_items (restaurant_id, name, description, category, price, is_veg) "
            "VALUES (?,?,?,?,?,?)",
            [(rid, n, d, c, p, v) for n, d, c, p, v in items],
        )
