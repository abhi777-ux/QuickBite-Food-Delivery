"""FR1: register, log in and manage profile and addresses."""
import sqlite3

from fastapi import APIRouter, Depends, Header, HTTPException

from ..database import get_db
from ..deps import get_current_user, require_role
from ..schemas import AddressIn, LoginIn, ProfileUpdateIn, RegisterIn
from ..security import hash_password, new_token, token_hash, verify_password

router = APIRouter(prefix="/api/auth", tags=["FR1 Accounts"])

SESSION_DAYS = 7


def public_user(conn, user) -> dict:
    data = {k: user[k] for k in ("id", "name", "email", "phone", "role")}
    data["is_active"] = bool(user["is_active"])
    if user["role"] == "restaurant":
        r = conn.execute("SELECT id FROM restaurants WHERE owner_id = ?", (user["id"],)).fetchone()
        data["restaurant_id"] = r["id"] if r else None
    return data


def _create_session(conn, user_id: int) -> str:
    token = new_token()
    conn.execute(
        "INSERT INTO sessions (token_hash, user_id, expires_at) "
        "VALUES (?, ?, datetime('now','localtime', ?))",
        (token_hash(token), user_id, f"+{SESSION_DAYS} days"),
    )
    return token


@router.post("/register", status_code=201)
def register(body: RegisterIn, conn: sqlite3.Connection = Depends(get_db)):
    if conn.execute("SELECT 1 FROM users WHERE email = ?", (body.email,)).fetchone():
        raise HTTPException(409, "An account with this email already exists")
    if body.role == "restaurant" and not body.restaurant_name:
        raise HTTPException(400, "Restaurant name is required for a restaurant account")

    cur = conn.execute(
        "INSERT INTO users (name, email, phone, password_hash, role) VALUES (?,?,?,?,?)",
        (body.name, body.email, body.phone, hash_password(body.password), body.role),
    )
    user_id = cur.lastrowid
    if body.role == "restaurant":
        conn.execute(
            "INSERT INTO restaurants (owner_id, name, cuisine, area, address) VALUES (?,?,?,?,?)",
            (user_id, body.restaurant_name, body.cuisine or "Multi-cuisine",
             body.area or "", body.restaurant_address or ""),
        )
    token = _create_session(conn, user_id)
    conn.commit()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return {"token": token, "user": public_user(conn, user)}


@router.post("/login")
def login(body: LoginIn, conn: sqlite3.Connection = Depends(get_db)):
    user = conn.execute("SELECT * FROM users WHERE email = ?", (body.email.lower(),)).fetchone()
    if user is None or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(401, "Incorrect email or password")
    if not user["is_active"]:
        raise HTTPException(403, "Your account has been deactivated by the admin")
    token = _create_session(conn, user["id"])
    conn.commit()
    return {"token": token, "user": public_user(conn, user)}


@router.post("/logout")
def logout(authorization: str | None = Header(default=None),
           user: dict = Depends(get_current_user),
           conn: sqlite3.Connection = Depends(get_db)):
    token = authorization.split(" ", 1)[1].strip()
    conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash(token),))
    conn.commit()
    return {"message": "Logged out"}


@router.get("/me")
def me(user: dict = Depends(get_current_user), conn: sqlite3.Connection = Depends(get_db)):
    return public_user(conn, user)


@router.put("/me")
def update_me(body: ProfileUpdateIn, user: dict = Depends(get_current_user),
              conn: sqlite3.Connection = Depends(get_db)):
    changes = body.model_dump(exclude_none=True)
    if not changes:
        raise HTTPException(400, "Nothing to update")
    sets = ", ".join(f"{k} = ?" for k in changes)
    conn.execute(f"UPDATE users SET {sets} WHERE id = ?", (*changes.values(), user["id"]))
    conn.commit()
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
    return public_user(conn, row)


# ---------------- addresses (customers) ----------------
customer = require_role("customer")


def _addresses(conn, user_id):
    return [dict(r) | {"is_default": bool(r["is_default"])} for r in conn.execute(
        "SELECT id, label, line, city, pincode, is_default FROM addresses "
        "WHERE user_id = ? ORDER BY is_default DESC, id", (user_id,))]


def _own_address(conn, address_id, user_id):
    row = conn.execute("SELECT * FROM addresses WHERE id = ? AND user_id = ?",
                       (address_id, user_id)).fetchone()
    if row is None:
        raise HTTPException(404, "Address not found")
    return row


@router.get("/addresses")
def list_addresses(user: dict = Depends(customer), conn: sqlite3.Connection = Depends(get_db)):
    return _addresses(conn, user["id"])


@router.post("/addresses", status_code=201)
def add_address(body: AddressIn, user: dict = Depends(customer),
                conn: sqlite3.Connection = Depends(get_db)):
    count = conn.execute("SELECT COUNT(*) FROM addresses WHERE user_id = ?", (user["id"],)).fetchone()[0]
    if count >= 10:
        raise HTTPException(400, "You can save at most 10 addresses")
    make_default = body.is_default or count == 0
    if make_default:
        conn.execute("UPDATE addresses SET is_default = 0 WHERE user_id = ?", (user["id"],))
    cur = conn.execute(
        "INSERT INTO addresses (user_id, label, line, city, pincode, is_default) VALUES (?,?,?,?,?,?)",
        (user["id"], body.label, body.line, body.city, body.pincode, int(make_default)),
    )
    conn.commit()
    return next(a for a in _addresses(conn, user["id"]) if a["id"] == cur.lastrowid)


@router.put("/addresses/{address_id}")
def update_address(address_id: int, body: AddressIn, user: dict = Depends(customer),
                   conn: sqlite3.Connection = Depends(get_db)):
    current = _own_address(conn, address_id, user["id"])
    make_default = body.is_default or bool(current["is_default"])
    if make_default:
        conn.execute("UPDATE addresses SET is_default = 0 WHERE user_id = ?", (user["id"],))
    conn.execute(
        "UPDATE addresses SET label=?, line=?, city=?, pincode=?, is_default=? WHERE id=?",
        (body.label, body.line, body.city, body.pincode, int(make_default), address_id),
    )
    conn.commit()
    return next(a for a in _addresses(conn, user["id"]) if a["id"] == address_id)


@router.delete("/addresses/{address_id}")
def delete_address(address_id: int, user: dict = Depends(customer),
                   conn: sqlite3.Connection = Depends(get_db)):
    row = _own_address(conn, address_id, user["id"])
    conn.execute("DELETE FROM addresses WHERE id = ?", (address_id,))
    if row["is_default"]:  # promote another address to default
        conn.execute(
            "UPDATE addresses SET is_default = 1 WHERE id = "
            "(SELECT id FROM addresses WHERE user_id = ? ORDER BY id LIMIT 1)", (user["id"],))
    conn.commit()
    return {"message": "Address deleted"}
