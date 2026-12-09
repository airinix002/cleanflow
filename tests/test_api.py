from datetime import datetime, timedelta, timezone
import secrets

import pytest
from fastapi.testclient import TestClient

from app import main
from app.accounts import create_account


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DEMO", False)
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "local.sqlite3")
    with TestClient(main.app) as client:
        yield client


def sign_in(client, role):
    email = f"{role}@cleanflow.invalid"
    password = secrets.token_urlsafe(24)
    create_account(email, f"Test {role}", password, role)
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    assert response.json()["user"]["role"] == role
    return {"Authorization": "Bearer " + response.json()["token"]}


def future():
    return (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()


def test_flow(local):
    client = local
    assert client.get("/api/health").status_code == 200
    for path, marker in {
        "/": 'id="glassSlider"',
        "/services": 'id="serviceCards"',
        "/how-it-works": 'data-page="process"',
        "/services/4": 'data-page="service"',
        "/faq": 'class="storyFAQ"',
        "/reviews": 'data-page="reviews"',
        "/order?service=4": 'id="orderForm"',
        "/login": 'id="loginForm"',
        "/crm/clients": 'data-view="clients"',
        "/crm/orders": 'data-view="orders"',
    }.items():
        page = client.get(path)
        assert page.status_code == 200 and marker in page.text
    assert 'id="orderForm"' not in client.get("/").text
    assert 'id="serviceCards"' in client.get("/").text
    assert '/static/room-before.jpg' in client.get("/").text
    assert '/static/team-at-work.jpg' in client.get("/how-it-works").text
    window_service = client.get("/services/4")
    assert "Миття вікон" in window_service.text
    assert 'href="/order?service=4"' in window_service.text
    assert "480 грн / вікно" in window_service.text
    assert client.get("/services/9999").status_code == 404
    assert client.get("/missing-page").status_code == 404
    assert client.get("/api/orders").status_code == 401
    login_page = client.get("/login").text
    assert 'Вхід до CRM</h1>' in login_page
    assert 'value=' not in next(line for line in login_page.splitlines() if 'id="loginPassword"' in line)
    services = client.get("/api/services").json()
    assert len(services) == 4
    order = client.post("/api/orders", json={
        "client": {"name": "Test User", "email": "first@cleanflow.invalid", "phone": "+3800000000", "address": "Demo District, Unit T"},
        "service_id": services[0]["id"], "area": 42, "extras": ["eco"], "scheduled_at": future(), "notes": "Test order",
    })
    assert order.status_code == 201 and order.json()["total"] > 0
    headers = sign_in(client, "admin")
    orders = client.get("/api/orders", headers=headers).json()
    assert len(orders) == 1
    assert orders[0]["total_uah"] == order.json()["total_uah"]
    assert client.patch(f'/api/orders/{order.json()["id"]}', headers=headers, json={"status": "confirmed"}).status_code == 200
    assert client.get("/api/analytics", headers=headers).json()["summary"]["orders"] == 1


def test_quote_contact_snapshot_and_logout(local):
    client = local
    start = future()
    payload = {"service_id": 4, "area": 3, "extras": ["eco"]}
    quote = client.post("/api/quote", json=payload)
    assert quote.status_code == 200
    assert quote.json()["total_uah"] == 2160
    assert client.post("/api/quote", json={**payload, "area": 3.5}).status_code == 422
    assert client.post("/api/quote", json={**payload, "extras": ["eco", "eco"]}).status_code == 422
    booking = {"name": "Test Profile", "email": "profile@cleanflow.invalid", "phone": "+3800000000", "address": "Demo District, Unit T"}
    first = client.post("/api/orders", json={**payload, "client": booking, "scheduled_at": start})
    assert first.status_code == 201
    booking.update(name="Test Updated", address="Demo District, Unit U")
    order = client.post("/api/orders", json={**payload, "client": booking, "scheduled_at": start})
    assert order.status_code == 201
    assert order.json()["total_uah"] == quote.json()["total_uah"]
    headers = sign_in(client, "admin")
    orders = client.get("/api/orders", headers=headers, params={"q": "test updated"}).json()
    assert [row["address"] for row in orders] == ["Demo District, Unit U"]
    assert orders[0]["total_uah"] == 2160
    profiles = client.get("/api/clients", headers=headers, params={"q": booking["email"]}).json()
    assert profiles[0]["name"] == "Test Profile"
    assert client.get("/api/auth/me", headers=headers).json()["role"] == "admin"
    with main.db() as conn:
        stored = conn.execute("SELECT token FROM sessions").fetchone()[0]
        assert stored == main.session_digest(headers["Authorization"])
        assert stored != headers["Authorization"].split()[1]
    assert client.post("/api/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/orders", headers=headers).status_code == 401
    assert client.get("/api/missing").status_code == 404


def test_demo_review_filters(local):
    client = local
    page = client.get("/reviews")
    assert page.status_code == 200
    assert page.text.count('class="reviewCard"') == 8
    assert "Імена, історії та оцінки вигадані" in page.text
    assert 'data-en="4.6">4,6</strong>' in page.text
    filtered = client.get("/reviews", params={"service": 4, "rating": 4})
    assert filtered.text.count('class="reviewCard"') == 1
    assert "Спочатку узгодили доступ" in filtered.text
    assert "Вікна після дощу" not in filtered.text
    empty = client.get("/reviews", params={"service": 4, "rating": 1})
    assert 'class="reviewEmpty"' in empty.text
    sorted_page = client.get("/reviews", params={"sort": "lowest"})
    assert sorted_page.text.index("Кухня після сезонного прибирання") < sorted_page.text.index("Регулярний догляд без зайвих пояснень")


def test_manager_and_client_permissions(local):
    manager = sign_in(local, "manager")
    customer = sign_in(local, "client")
    for endpoint in ("/api/orders", "/api/clients", "/api/analytics"):
        assert local.get(endpoint, headers=manager).status_code == 200
        assert local.get(endpoint, headers=customer).status_code == 403
    payload = {
        "service_id": 1, "area": 40, "scheduled_at": future(),
        "client": {"name": "Test Buyer", "email": "buyer@cleanflow.invalid", "phone": "+3800000000", "address": "Demo District, Unit B"},
    }
    order = local.post("/api/orders", json=payload)
    assert order.status_code == 201
    path = f'/api/orders/{order.json()["id"]}'
    assert local.patch(path, headers=customer, json={"status": "confirmed"}).status_code == 403
    assert local.patch(path, headers=manager, json={"status": "confirmed"}).status_code == 200
    assert local.get("/api/auth/me", headers=customer).json()["role"] == "client"
    with main.db() as conn:
        conn.execute("UPDATE sessions SET expires_at=? WHERE token=?",
                     ("2000-01-01", main.session_digest(manager["Authorization"])))
    assert local.get("/api/orders", headers=manager).status_code == 401


@pytest.mark.parametrize(("route", "limit"), [("/api/auth/login", 5), ("/api/orders", 10)])
def test_rate_limits(local, route, limit):
    for n in range(limit):
        assert local.post(route, json={}, headers={"X-Forwarded-For": f"192.0.2.{n}"}).status_code == 422
    throttled = local.post(route, json={})
    assert throttled.status_code == 429
    assert 1 <= int(throttled.headers["Retry-After"]) <= 60
    assert throttled.headers["Cache-Control"] == "no-store"
