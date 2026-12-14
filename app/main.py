"""FastAPI application: mounts the REST API under /api and serves the frontend from /static."""
import sqlite3
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .database import PROJECT_ROOT, get_db_path, init_db
from .routers import admin, auth, cart, delivery, notifications, orders, owner, restaurants


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()   # creates tables and demo data on first run
    yield


app = FastAPI(
    title="QuickBite Food Delivery API",
    description="RAD Food Delivery Application (ESC501 mini project): FastAPI + SQLite backend.",
    version="1.0.0",
    lifespan=lifespan,
)

for r in (auth, restaurants, cart, orders, owner, delivery, notifications, admin):
    app.include_router(r.router)


@app.exception_handler(sqlite3.IntegrityError)
async def integrity_error(_request: Request, exc: sqlite3.IntegrityError):
    return JSONResponse(status_code=409, content={"detail": "Database constraint failed: " + str(exc)})


@app.get("/api/health", tags=["System"])
def health():
    from .database import connect
    conn = connect()
    try:
        conn.execute("SELECT 1").fetchone()
        return {"status": "ok", "database": get_db_path()}
    finally:
        conn.close()


# Frontend (HTML/CSS/JS). Mounted last so /api routes take priority.
app.mount("/", StaticFiles(directory=PROJECT_ROOT / "static", html=True), name="static")
