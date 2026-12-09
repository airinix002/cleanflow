from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator
from .security import RateLimiter, security_headers
from .website import register_pages

ROOT = Path(__file__).resolve().parents[1]
MODE = os.getenv("CLEANFLOW_MODE", "local")
if MODE not in {"local", "demo"}:
    raise RuntimeError("CLEANFLOW_MODE must be local or demo")
DEMO = MODE == "demo"
HTTPS_AT_EDGE = DEMO and os.getenv("CLEANFLOW_HTTPS") == "1"
DB_PATH = Path(os.getenv("DATABASE_PATH", ROOT / "data/cleanflow-local.sqlite3"))
DEMO_DB_PATH = Path(os.getenv("DEMO_DATABASE_PATH", ROOT / "data/cleanflow-demo.sqlite3"))
STATIC = ROOT / "static"
SERVICES = (
    (1, "Підтримувальне прибирання", "Maintenance cleaning", "m²", 1.8),
    (2, "Генеральне прибирання", "Deep cleaning", "m²", 3.2),
    (3, "Після ремонту", "Post-renovation", "m²", 4.4),
    (4, "Миття вікон", "Window cleaning", "unit", 12.0),
)
DEMO_EXAMPLE = {"service_id": 4, "area": 3, "extras": ["eco"]}
DEMO_CONTACT = {
    "name": "Demo Apartment A", "email": "apartment-a@cleanflow.invalid",
    "phone": "+380 00 000 00 00", "address": "Demo District, Unit A",
}


@contextmanager
def db(*, initialize: bool = False):
    database = DEMO_DB_PATH if DEMO else DB_PATH
    read_only = DEMO and not initialize
    target = f"{database.resolve().as_uri()}?mode=ro" if read_only else database
    conn = sqlite3.connect(target, uri=read_only)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.create_function("casefold", 1, lambda value: (value or "").casefold(), deterministic=True)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def password_hash(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)
    return f"pbkdf2_sha256$600000${salt.hex()}${digest.hex()}"


def password_ok(password: str, encoded: str) -> bool:
    try:
        scheme, rounds, salt, digest = encoded.split("$")
        if scheme != "pbkdf2_sha256" or int(rounds) not in (210_000, 600_000):
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(rounds))
        return hmac.compare_digest(actual.hex(), digest)
    except (ValueError, TypeError):
        return False


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def init_db():
    database = DEMO_DB_PATH if DEMO else DB_PATH
    if DEMO_DB_PATH.resolve() == DB_PATH.resolve():
        raise RuntimeError("The demo and local database paths must be distinct")
    database.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with db(initialize=True) as c:
        c.execute("BEGIN IMMEDIATE")
        tables = {row[0] for row in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if DEMO and tables and ("cleanflow_demo" not in tables or not c.execute(
            "SELECT 1 FROM cleanflow_demo WHERE version=1"
        ).fetchone()):
            raise RuntimeError("Refusing to open a non-demo database in demo mode")
        if not DEMO and "cleanflow_demo" in tables:
            raise RuntimeError("Refusing to open a demo database in local mode")
        schema = """
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, name TEXT NOT NULL, password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','manager','client')));
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, expires_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS services(id INTEGER PRIMARY KEY, name_uk TEXT NOT NULL, name_en TEXT NOT NULL, unit TEXT NOT NULL, price REAL NOT NULL, active INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS clients(id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL, phone TEXT NOT NULL, address TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, client_id INTEGER NOT NULL REFERENCES clients(id), service_id INTEGER NOT NULL REFERENCES services(id), area REAL NOT NULL, extras TEXT NOT NULL, total REAL NOT NULL, scheduled_at TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('new','confirmed','in_progress','completed','cancelled')), notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL);
        """
        for statement in schema.strip().rstrip(";").split(";"):
            c.execute(statement)
        columns = {row["name"] for row in c.execute("PRAGMA table_info(orders)")}
        if "contact_snapshot" not in columns:
            c.execute("ALTER TABLE orders ADD COLUMN contact_snapshot TEXT")
        c.executemany("INSERT OR IGNORE INTO services(id,name_uk,name_en,unit,price) VALUES(?,?,?,?,?)", SERVICES)
        if DEMO and not tables:
            seed_demo(c)


class Login(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)


class ClientIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    phone: str = Field(min_length=7, max_length=24, pattern=r"^\+?[0-9 ()-]+$")
    address: str = Field(min_length=5, max_length=160)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        if not 7 <= sum(digit.isdigit() for digit in value) <= 15:
            raise ValueError("Enter a phone number with 7–15 digits")
        return value


class QuoteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    service_id: int
    area: float = Field(ge=0.1, le=2000)
    extras: list[Literal["windows", "oven", "fridge", "eco"]] = Field(default_factory=list, max_length=4)


class OrderIn(QuoteIn):
    client: ClientIn
    scheduled_at: datetime
    notes: str = Field(default="", max_length=500)


class StatusIn(BaseModel):
    status: Literal["new", "confirmed", "in_progress", "completed", "cancelled"]


def require_local():
    if DEMO:
        raise HTTPException(403, "Unavailable in public demo")


def session_digest(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer ") or len(authorization) != 50:
        raise HTTPException(401, "Authentication required")
    return hashlib.sha256(authorization[7:].encode()).hexdigest()


def current_user(authorization: Annotated[str | None, Header()] = None):
    require_local()
    digest = session_digest(authorization)
    with db() as c:
        row = c.execute("SELECT u.name,u.role FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=? AND s.expires_at>?", (digest, now())).fetchone()
    if not row:
        raise HTTPException(401, "Session expired")
    return dict(row)


def staff(authorization: Annotated[str | None, Header()] = None):
    user = current_user(authorization)
    if user["role"] not in ("admin", "manager"):
        raise HTTPException(403, "Staff access required")
    return user


def crm_reader(authorization: Annotated[str | None, Header()] = None):
    if not DEMO:
        staff(authorization)


@asynccontextmanager
async def lifespan(instance: FastAPI):
    init_db()
    instance.state.rate_limiter = RateLimiter()
    yield


app = FastAPI(title="CleanFlow API", version="1.0.0", lifespan=lifespan,
              docs_url=None, redoc_url=None, openapi_url=None)

REQUEST_LIMITS = {"/api/auth/login": 5, "/api/orders": 10, "/api/demo/order-preview": 10}


@app.middleware("http")
async def protect_requests(request: Request, call_next):
    path = request.url.path.rstrip("/")
    limit = REQUEST_LIMITS.get(path) if request.method == "POST" else None
    ip = request.client.host if request.client else "unknown"
    wait = request.app.state.rate_limiter.retry_after((ip, path), limit) if limit else None
    if wait:
        response = JSONResponse({"detail": "Too many requests"}, status_code=429,
                                headers={"Retry-After": str(wait)})
    elif DEMO and (path.startswith("/api/auth/") or
                   (path.startswith("/api/") and request.method not in ("GET", "HEAD")
                    and (request.method, path) not in {("POST", "/api/quote"), ("POST", "/api/demo/order-preview")})):
        response = JSONResponse({"detail": "Unavailable in public demo"}, status_code=403)
    else:
        response = await call_next(request)
    response.headers.update(security_headers(HTTPS_AT_EDGE or request.url.scheme == "https"))
    if path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(_request, _error):
    return JSONResponse({"detail": "Invalid request fields"}, status_code=422)


@app.exception_handler(sqlite3.Error)
async def sqlite_error(_, exc):
    return JSONResponse(status_code=500, content={"detail": "Database operation failed"})


@app.get("/api/health")
def health():
    with db() as conn:
        if not conn.execute("SELECT 1 FROM services WHERE active=1 LIMIT 1").fetchone():
            raise HTTPException(503, "Catalog unavailable")
    return {"status": "ok", "app": "CleanFlow", "mode": "demo" if DEMO else "local"}


DUMMY_PASSWORD_HASH = password_hash(secrets.token_urlsafe(24))


@app.post("/api/auth/login", dependencies=[Depends(require_local)])
def login(data: Login):
    with db() as c:
        user = c.execute("SELECT * FROM users WHERE lower(email)=lower(?)", (data.email,)).fetchone()
        if not password_ok(data.password, user["password_hash"] if user else DUMMY_PASSWORD_HASH) or not user:
            raise HTTPException(401, "Invalid email or password")
        token = secrets.token_urlsafe(32)
        c.execute("DELETE FROM sessions WHERE expires_at<=?", (now(),))
        c.execute("INSERT INTO sessions VALUES(?,?,?)", (
            session_digest("Bearer " + token), user["id"],
            (datetime.now(timezone.utc) + timedelta(hours=12)).isoformat(),
        ))
    return {"token": token, "user": {"name": user["name"], "email": user["email"], "role": user["role"]}}


@app.get("/api/auth/me")
def me(account=Depends(current_user)):
    return {"name": account["name"], "role": account["role"]}


@app.post("/api/auth/logout", dependencies=[Depends(require_local)])
def logout(authorization: Annotated[str | None, Header()] = None):
    if authorization and authorization.startswith("Bearer "):
        with db() as conn:
            conn.execute("DELETE FROM sessions WHERE token=?", (session_digest(authorization),))
    return {"ok": True}


@app.get("/api/services")
def services():
    with db() as conn:
        return [
            {**dict(row), "price_uah": to_uah(row["price"])}
            for row in conn.execute("SELECT * FROM services WHERE active=1")
        ]


def find_service(service_id: int) -> dict | None:
    with db() as conn:
        row = conn.execute("SELECT * FROM services WHERE id=? AND active=1", (service_id,)).fetchone()
    return {**dict(row), "price_uah": to_uah(row["price"])} if row else None


EXTRA_FEES = {"windows": 36, "oven": 48, "fridge": 36, "eco": 18}


def to_uah(amount: float) -> float:
    # Historical demo records use 40 UAH per stored price unit.
    return round(amount * 40, 2)


def calculate_quote(conn, data: QuoteIn):
    service = conn.execute("SELECT * FROM services WHERE id=? AND active=1", (data.service_id,)).fetchone()
    if service is None:
        raise HTTPException(404, "Service not found")
    if service["unit"] == "unit" and not data.area.is_integer():
        raise HTTPException(422, "Enter a whole number of windows")
    if len(set(data.extras)) != len(data.extras):
        raise HTTPException(422, "Extras must be unique")
    return round(service["price"] * data.area + sum(EXTRA_FEES[x] for x in data.extras), 2)


def seed_demo(conn):
    conn.execute("CREATE TABLE cleanflow_demo(version INTEGER PRIMARY KEY)")
    conn.execute("INSERT INTO cleanflow_demo VALUES(1)")
    contacts = [DEMO_CONTACT, {
        "name": "Demo Studio B", "email": "studio-b@cleanflow.invalid",
        "phone": "+380 00 000 00 00", "address": "Demo District, Unit B",
    }, {
        "name": "Demo Workshop C", "email": "workshop-c@cleanflow.invalid",
        "phone": "+380 00 000 00 00", "address": "Demo District, Unit C",
    }]
    created = now()
    conn.executemany("INSERT INTO clients(name,email,phone,address,created_at) VALUES(?,?,?,?,?)", [
        (*contact.values(), created) for contact in contacts
    ])
    today = datetime.now(timezone.utc).replace(hour=10, minute=0, second=0, microsecond=0)
    examples = [
        (1, DEMO_EXAMPLE, "new", 2),
        (2, {"service_id": 1, "area": 65, "extras": ["windows"]}, "in_progress", 0),
        (3, {"service_id": 3, "area": 42, "extras": []}, "completed", -35),
        (1, {"service_id": 2, "area": 55, "extras": ["oven"]}, "completed", -67),
        (2, {"service_id": 1, "area": 35, "extras": ["eco"]}, "cancelled", -29),
        (3, {"service_id": 4, "area": 6, "extras": []}, "confirmed", 4),
    ]
    for client_id, inputs, status, days in examples:
        data = QuoteIn(**inputs)
        conn.execute("""
            INSERT INTO orders(client_id,service_id,area,extras,total,scheduled_at,status,created_at)
            VALUES(?,?,?,?,?,?,?,?)
        """, (client_id, data.service_id, data.area, json.dumps(data.extras), calculate_quote(conn, data),
              (today + timedelta(days=days)).isoformat(), status, created))


@app.post("/api/quote")
def quote(data: QuoteIn):
    with db() as conn:
        total = calculate_quote(conn, data)
    return {"total": total, "total_uah": to_uah(total)}


@app.get("/api/demo/example")
def demo_example():
    if not DEMO:
        raise HTTPException(404, "Demo unavailable")
    with db() as conn:
        sample = conn.execute("SELECT scheduled_at FROM orders WHERE id=1").fetchone()
    return {"quote": DEMO_EXAMPLE, "contact": DEMO_CONTACT, "scheduled_at": sample["scheduled_at"], "order_id": 1}


@app.post("/api/demo/order-preview")
def order_preview(data: QuoteIn):
    if not DEMO:
        raise HTTPException(404, "Demo unavailable")
    amount = quote(data)
    return {**amount, "demo": True, "order_id": 1 if data.model_dump() == DEMO_EXAMPLE else None}


@app.post("/api/orders", status_code=201, dependencies=[Depends(require_local)])
def create_order(data: OrderIn):
    if data.scheduled_at.replace(tzinfo=data.scheduled_at.tzinfo or timezone.utc) < datetime.now(timezone.utc):
        raise HTTPException(422, "Scheduled time must be in the future")
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        total = calculate_quote(c, data)
        client = c.execute("SELECT * FROM clients WHERE lower(email)=lower(?)", (data.client.email,)).fetchone()
        if client:
            cid = client["id"]
        else:
            cur = c.execute("INSERT INTO clients(name,email,phone,address,created_at) VALUES(?,?,?,?,?)", (*data.client.model_dump().values(), now()))
            cid = cur.lastrowid
        cur = c.execute("""
            INSERT INTO orders(client_id,service_id,area,extras,total,scheduled_at,status,notes,created_at,contact_snapshot)
            VALUES(?,?,?,?,?,?,?,?,?,?)
        """, (cid, data.service_id, data.area, json.dumps(data.extras), total, data.scheduled_at.isoformat(),
              "new", data.notes, now(), data.client.model_dump_json()))
    return {"id": cur.lastrowid, "total": total, "total_uah": to_uah(total), "status": "new"}


@app.get("/api/orders")
def list_orders(status: str | None = None, q: Annotated[str, Query(max_length=120)] = "",
                order_id: Annotated[int | None, Query(gt=0)] = None, _reader=Depends(crm_reader)):
    sql = """SELECT o.*, c.name client_name, c.email, c.phone, c.address, s.name_en service_en, s.name_uk service_uk
             FROM orders o JOIN clients c ON c.id=o.client_id JOIN services s ON s.id=o.service_id WHERE 1=1"""
    args: list[str | int] = []
    if status:
        sql += " AND o.status=?"
        args.append(status)
    if order_id:
        sql += " AND o.id=?"
        args.append(order_id)
    if q:
        sql += """ AND (instr(casefold(COALESCE(json_extract(o.contact_snapshot, '$.name'),c.name)), ?) > 0
                        OR instr(casefold(c.email), ?) > 0)"""
        args += [q.strip().casefold()] * 2
    with db() as conn:
        orders = [dict(row) for row in conn.execute(sql + " ORDER BY o.scheduled_at", args)]
    for order in orders:
        snapshot = order.pop("contact_snapshot")
        if snapshot:
            contact = json.loads(snapshot)
            order.update(client_name=contact["name"], email=contact["email"], phone=contact["phone"], address=contact["address"])
        order["total_uah"] = to_uah(order["total"])
    return orders


@app.patch("/api/orders/{order_id}", dependencies=[Depends(require_local)])
def update_order(order_id: int, data: StatusIn, user=Depends(staff)):
    with db() as c:
        cur = c.execute("UPDATE orders SET status=? WHERE id=?", (data.status, order_id))
        if not cur.rowcount:
            raise HTTPException(404, "Order not found")
    return {"ok": True}


@app.get("/api/clients")
def list_clients(q: Annotated[str, Query(max_length=120)] = "", _reader=Depends(crm_reader)):
    with db() as c:
        search = q.strip().casefold()
        return [{**dict(row), "spent_uah": to_uah(row["spent"])} for row in c.execute("""
            SELECT c.*,COUNT(o.id) orders,
                   COALESCE(SUM(CASE WHEN o.status!='cancelled' THEN o.total ELSE 0 END),0) spent
            FROM clients c LEFT JOIN orders o ON o.client_id=c.id
            WHERE instr(casefold(c.name), ?) > 0 OR instr(casefold(c.email), ?) > 0
            GROUP BY c.id ORDER BY c.created_at DESC
        """, (search, search))]


@app.get("/api/analytics")
def analytics(_reader=Depends(crm_reader)):
    with db() as c:
        summary=dict(c.execute("SELECT COUNT(*) orders,ROUND(COALESCE(SUM(CASE WHEN status!='cancelled' THEN total END),0),2) revenue,ROUND(COALESCE(AVG(CASE WHEN status!='cancelled' THEN total END),0),2) avg_order,COUNT(DISTINCT client_id) clients FROM orders").fetchone())
        statuses=[dict(x) for x in c.execute("SELECT status label,COUNT(*) value FROM orders GROUP BY status")]
        monthly=[dict(x) for x in c.execute("SELECT substr(scheduled_at,1,7) month,ROUND(SUM(total),2) revenue FROM orders WHERE status!='cancelled' GROUP BY month ORDER BY month")]
    summary.update(revenue_uah=to_uah(summary["revenue"]), avg_order_uah=to_uah(summary["avg_order"]))
    for month in monthly:
        month["revenue_uah"] = to_uah(month["revenue"])
    return {"summary":summary,"statuses":statuses,"monthly":monthly}


app.mount("/static", StaticFiles(directory=STATIC), name="static")


register_pages(app, find_service, services, lambda: DEMO)
