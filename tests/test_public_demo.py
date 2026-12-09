import sqlite3

import pytest
from fastapi.testclient import TestClient

from app import main


@pytest.fixture
def demo(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DEMO", True)
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "local.sqlite3")
    monkeypatch.setattr(main, "DEMO_DB_PATH", tmp_path / "demo.sqlite3")
    with TestClient(main.app, base_url="https://testserver") as client:
        yield client


def test_demo_example_and_shared_db_are_read_only(demo):
    assert demo.get("/api/health").json()["mode"] == "demo"
    before = main.DEMO_DB_PATH.read_bytes()
    example = demo.get("/api/demo/example").json()
    assert example["contact"]["email"].endswith(".invalid")
    payload = example["quote"]
    quote = demo.post("/api/quote", json=payload)
    preview = demo.post("/api/demo/order-preview", json=payload)
    assert quote.status_code == preview.status_code == 200
    orders = demo.get("/api/orders", params={"order_id": example["order_id"]}).json()
    assert len(orders) == 1
    assert orders[0]["id"] == preview.json()["order_id"] == example["order_id"]
    assert orders[0]["total_uah"] == preview.json()["total_uah"] == quote.json()["total_uah"] == 2160
    changed = demo.post("/api/demo/order-preview", json={**payload, "area": 4}).json()
    assert changed["order_id"] is None and changed["total_uah"] == 2640
    for endpoint in ("/api/quote", "/api/demo/order-preview"):
        for field in ("client", "email", "phone", "address", "notes", "scheduled_at"):
            response = demo.post(endpoint, json={**payload, field: "unsolicited contact data"})
            assert response.status_code == 422
            assert "unsolicited" not in response.text

    for method, endpoint in (
        ("post", "/api/orders"), ("patch", "/api/orders/1"), ("delete", "/api/orders/1"),
        ("post", "/api/auth/login"), ("post", "/api/auth/logout"), ("get", "/api/auth/me"),
    ):
        assert demo.request(method, endpoint, json={"notes": "arbitrary"}).status_code == 403
    assert len(demo.get("/api/orders", params={"status": "completed"}).json()) == 2
    assert len(demo.get("/api/clients", params={"q": "studio b"}).json()) == 1
    stats = demo.get("/api/analytics").json()
    assert stats["summary"]["orders"] == 6 and len(stats["monthly"]) >= 3
    with main.db() as conn:
        assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            conn.execute("UPDATE orders SET status='completed'")
    assert main.DEMO_DB_PATH.read_bytes() == before
    assert not main.DB_PATH.exists()


def test_demo_headers_and_ui(demo):
    page = demo.get("/order")
    assert 'data-mode="demo"' in page.text and "Portfolio demo" in page.text
    assert "Демо для портфоліо" in page.text
    assert 'id="notes"' not in page.text and 'id="phone"' not in page.text
    assert demo.get("/login", follow_redirects=False).headers["Location"] == "/crm"
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert demo.get(path).status_code == 404
    assert page.headers["X-Content-Type-Options"] == "nosniff"
    assert "frame-ancestors 'none'" in page.headers["Content-Security-Policy"]
    assert page.headers["Strict-Transport-Security"] == "max-age=31536000"
    assert demo.get("/api/orders").headers["Cache-Control"] == "no-store"


def test_demo_restarts_without_duplicate_seeds(demo):
    with TestClient(main.app) as restarted:
        assert restarted.get("/api/health").status_code == 200
        assert len(restarted.get("/api/orders").json()) == 6


def test_preview_rate_limit(demo):
    for _ in range(10):
        assert demo.post("/api/demo/order-preview", json=main.DEMO_EXAMPLE).status_code == 200
    blocked = demo.post("/api/demo/order-preview", json=main.DEMO_EXAMPLE)
    assert blocked.status_code == 429
    assert blocked.headers["Retry-After"]
    assert demo.post("/api/quote", json=main.DEMO_EXAMPLE).status_code == 200


def test_demo_refuses_non_demo_database(tmp_path, monkeypatch):
    path = tmp_path / "existing.sqlite3"
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE clients(id INTEGER)")
    fingerprint = path.read_bytes()
    monkeypatch.setattr(main, "DEMO", True)
    monkeypatch.setattr(main, "DEMO_DB_PATH", path)
    with pytest.raises(RuntimeError, match="non-demo database"):
        main.init_db()
    assert path.read_bytes() == fingerprint
