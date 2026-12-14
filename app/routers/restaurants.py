"""FR2: search and browse restaurants and menus (public, no login needed)."""
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Query

from ..database import get_db

router = APIRouter(prefix="/api/restaurants", tags=["FR2 Browse"])


def _restaurant_out(r) -> dict:
    return {
        "id": r["id"], "name": r["name"], "cuisine": r["cuisine"], "area": r["area"],
        "address": r["address"], "is_open": bool(r["is_open"]),
        "item_count": r["item_count"], "min_price": r["min_price"],
    }


@router.get("")
def list_restaurants(q: str | None = Query(default=None, max_length=60),
                     cuisine: str | None = Query(default=None, max_length=40),
                     veg_only: bool = False,
                     conn: sqlite3.Connection = Depends(get_db)):
    sql = """SELECT r.*, COUNT(m.id) AS item_count, MIN(m.price) AS min_price
             FROM restaurants r
             LEFT JOIN menu_items m ON m.restaurant_id = r.id AND m.is_available = 1
             WHERE r.is_active = 1"""
    params: list = []
    if q and q.strip():
        like = f"%{q.strip()}%"
        sql += """ AND (r.name LIKE ? OR r.cuisine LIKE ? OR r.area LIKE ?
                   OR EXISTS (SELECT 1 FROM menu_items mi WHERE mi.restaurant_id = r.id
                              AND mi.name LIKE ?))"""
        params += [like] * 4
    if cuisine:
        sql += " AND r.cuisine = ?"
        params.append(cuisine)
    if veg_only:
        sql += " AND EXISTS (SELECT 1 FROM menu_items mv WHERE mv.restaurant_id = r.id AND mv.is_veg = 1)"
    sql += " GROUP BY r.id ORDER BY r.is_open DESC, r.name"
    return [_restaurant_out(r) for r in conn.execute(sql, params)]


@router.get("/cuisines")
def cuisines(conn: sqlite3.Connection = Depends(get_db)):
    return [r[0] for r in conn.execute(
        "SELECT DISTINCT cuisine FROM restaurants WHERE is_active = 1 ORDER BY cuisine")]


@router.get("/{restaurant_id}")
def restaurant_menu(restaurant_id: int, conn: sqlite3.Connection = Depends(get_db)):
    r = conn.execute(
        """SELECT r.*, COUNT(m.id) AS item_count, MIN(m.price) AS min_price
           FROM restaurants r
           LEFT JOIN menu_items m ON m.restaurant_id = r.id AND m.is_available = 1
           WHERE r.id = ? AND r.is_active = 1 GROUP BY r.id""",
        (restaurant_id,),
    ).fetchone()
    if r is None:
        raise HTTPException(404, "Restaurant not found")
    menu = [dict(m) | {"is_veg": bool(m["is_veg"]), "is_available": bool(m["is_available"])}
            for m in conn.execute(
                "SELECT id, name, description, category, price, is_veg, is_available "
                "FROM menu_items WHERE restaurant_id = ? ORDER BY category, name", (restaurant_id,))]
    return _restaurant_out(r) | {"menu": menu}
