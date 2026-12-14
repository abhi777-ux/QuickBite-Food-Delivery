# QuickBite: Food Delivery Web Application

Working implementation of the ESC501 mini project **"Applying RAD Model for Developing a Food Delivery Application"**
(Techno Main Salt Lake, Section C, 2026-27).
It covers all ten functional requirements (FR1–FR10) from Table I of the report.

| Layer | Technology |
|---|---|
| Backend | Python 3.10+ with **FastAPI** (REST API under `/api`) |
| Database | **SQLite** (`food_delivery.db`, created automatically) |
| Frontend | Plain **HTML, CSS, JavaScript** (served by the same FastAPI app) |
| Tests | **pytest**: 151 automated tests, all passing; 3 manual tests |

---

## 1. Quick start

```bash
# 1. (optional) create a virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # Linux / macOS

# 2. install dependencies
pip install -r requirements.txt

# 3. start the server
python run.py
```

Open **http://127.0.0.1:8000** in your browser.
On first start the app creates `food_delivery.db` with demo data.
To start again from fresh demo data, stop the server, delete `food_delivery.db` and run `python run.py` again.

Interactive API documentation (Swagger) is at **http://127.0.0.1:8000/docs**.

## 2. Demo accounts

All demo accounts use the password **`password123`**.

| Role | Email | Lands on |
|---|---|---|
| Customer | customer@food.com | Restaurants (home) |
| Restaurant owner (Biryani House) | biryani@food.com | My Restaurant |
| Restaurant owner (Burger Point) | burger@food.com | My Restaurant |
| Restaurant owner (Green Bowl) | greenbowl@food.com | My Restaurant |
| Delivery partner | delivery@food.com | Deliveries |
| Admin | admin@food.com | Admin Panel |

You can also sign up new customers, restaurant owners and delivery partners from the **Log in / Sign up** page.

### Test payment details (simulated gateway, no real money)

| Method | Approved | Declined (to see the failure path) |
|---|---|---|
| UPI | any valid ID, e.g. `riya@okaxis` | `fail@upi` |
| Card | `4111 1111 1111 1111`, any future expiry (MM/YY), any 3-digit CVV, any name | `4000 0000 0000 0002` |
| Cash on delivery | always accepted; marked PAID when the rider delivers | – |

A declined payment leaves the cart untouched and creates no order.

## 3. Try the full flow (about 2 minutes)

1. **Customer** (`customer@food.com`): open *Burger Point*, add Burger and Fries. The cart shows a fee of ₹30, an ETA of 26 min and a total of ₹328 (the same numbers as the report's TC7–TC9). Pay with UPI `riya@okaxis`.
2. **Restaurant** (`burger@food.com`, use another browser or an incognito window): **Accept**, then **Start preparing**, then **Mark ready for pickup**.
3. **Delivery partner** (`delivery@food.com`): *Available tasks* → **Accept task** → **Navigate** (Google Maps) → **Mark picked up** → **Mark delivered**.
4. **Customer**: *My Orders* shows the tracker moving to *Delivered*, and the 🔔 bell lists every update.
5. Customer → *Help & complaints* → raise a complaint. **Admin** (`admin@food.com`) resolves it, and the customer is notified.

## 4. Functional requirements → where to find them

| FR | Requirement (report Table I) | Page(s) | API |
|---|---|---|---|
| FR1 | Register, log in, manage profile and addresses | login, profile | `/api/auth/*` |
| FR2 | Search and browse restaurants and menus | index, restaurant | `/api/restaurants*` |
| FR3 | Add to cart, change quantity, remove items | restaurant, cart | `/api/cart*` |
| FR4 | Delivery fee, ETA and total before checkout | restaurant, cart | `/api/cart` |
| FR5 | Pay by UPI, card or cash on delivery | cart | `/api/orders/checkout` |
| FR6 | Add/update menu items, prices, availability | owner | `/api/owner/menu*` |
| FR7 | Accept/reject orders, update preparation status | owner | `/api/owner/orders*` |
| FR8 | Receive tasks, navigate, mark delivered | delivery | `/api/delivery/*` |
| FR9 | Track order status, receive notifications | orders, bell on every page | `/api/orders*`, `/api/notifications*` |
| FR10 | Manage users, restaurants, complaints | admin, orders (complaints tab) | `/api/admin/*`, `/api/complaints` |

**Business rules** (from the report's `cart.py`): delivery fee ₹30 for a non-empty cart; ETA = 25 min + 1 min for each item after the first; total = subtotal + fee.
Order flow: `PLACED → ACCEPTED → PREPARING → READY → PICKED_UP → DELIVERED` (or `PLACED → REJECTED`, which refunds a paid order).
A cart holds items from one restaurant at a time.

## 5. Running the tests

```bash
python -m pytest            # 151 tests, about 15 seconds
python -m pytest -v         # list every test
```

Every test runs against its own temporary SQLite database, so tests never touch `food_delivery.db`.

| File | Covers |
|---|---|
| `tests/test_fr01_accounts.py` … `tests/test_fr10_admin.py` | one file per functional requirement |
| `tests/test_system_integration.py` | DB connection, schema and constraints, restart persistence, every page served, frontend→backend route check, full end-to-end journey |

The report's 11 cart test cases (TC1–TC11) are included and now run against the real API and database (see `test_fr03_cart.py` and `test_fr04_pricing.py`).

### Test-case sheet

`docs/Test_Cases.xlsx` has three sheets:
* **Summary**: pass counts per requirement (formulas).
* **Automated Test Cases**: all 151 tests with scenario, data, expected result, actual result and status.
* **Manual Test Cases**: 3 tests for you to run. Fill in the yellow cells (Actual result, Status, Tested by, Date).

`docs/Test_Case_Document.xlsx` presents the same testing in the faculty's **Test Case Template** format, one test case per sheet:
* **Test Case 1–10 (QB_001–QB_010)**: one key scenario per functional requirement FR1–FR10. Each was executed step by step on the app with a fresh database, and all passed.
* **Test Case 11–13 (QB_011–QB_013)**: the 3 manual tests. Fill in Tester's Name, Date Tested, Actual Results and Pass/Fail after running them.

To regenerate the summary sheet after changing tests:

```bash
pip install openpyxl
python -m pytest --junitxml=docs/pytest_results.xml
python tools/generate_test_sheet.py
```

## 6. Project structure

```
FoodDeliveryApp/
├── run.py                      # starts the server (uvicorn) on port 8000
├── push_to_github.ps1          # one-command upload to GitHub (Windows)
├── requirements.txt
├── pytest.ini
├── app/
│   ├── main.py                 # FastAPI app, routers, static files
│   ├── database.py             # SQLite connection, schema, demo data
│   ├── security.py             # PBKDF2 password hashing, session tokens
│   ├── deps.py                 # login and role checks
│   ├── schemas.py              # request validation (Pydantic)
│   ├── pricing.py              # fee / ETA / total rules (report Appendix B)
│   ├── payment.py              # simulated UPI / card / COD gateway
│   ├── services.py             # notifications, order details, helpers
│   └── routers/                # auth, restaurants, cart, orders, owner, delivery, notifications, admin
├── static/                     # frontend: 9 HTML pages, css/style.css, js/api.js
├── tests/                      # pytest suite
├── tools/                      # generate_test_sheet.py, make_dfd.py
├── documents/                  # DFD (Level 0, 1, 2) + data dictionary
└── docs/
    ├── Requirements_Document.docx
    ├── Test_Cases.xlsx
    ├── Test_Case_Document.xlsx # test cases in the template format
    └── pytest_results.xml      # raw output of the last test run
```

## 7. Database

SQLite with foreign keys switched on and CHECK constraints (for example price > 0 and valid order statuses).
Tables: `users, sessions, addresses, restaurants, menu_items, cart_items, orders, order_items, order_events, payments, notifications, complaints`.
To use a different database file, set the environment variable before starting:

```bash
set FD_DB_PATH=C:\path\my.db        # Windows (cmd)
export FD_DB_PATH=/path/my.db       # Linux / macOS
```

You can open the database with *DB Browser for SQLite* to inspect the data.

## 8. Security notes

* Passwords are stored as salted PBKDF2-SHA256 hashes; only a SHA-256 hash of each session token is stored.
* All SQL is parameterised; every endpoint checks the user's role; the UI escapes all text it displays.
* Card numbers and CVVs are never stored (only "Card ending 1234").

## 9. Troubleshooting

| Problem | Fix |
|---|---|
| `Address already in use` | Another program is using port 8000. Close it or change the port in `run.py`. |
| Pages show "Cannot reach the server" | Make sure `python run.py` is still running. |
| Want fresh demo data | Stop the server and delete `food_delivery.db`. |
| `ModuleNotFoundError: fastapi` | Run `pip install -r requirements.txt` in the same Python environment. |
