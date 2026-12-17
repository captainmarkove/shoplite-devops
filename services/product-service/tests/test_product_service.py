import pytest

import app as product_app

ROWS = [(1, "Mechanical Keyboard", 8500, 40), (2, "Wireless Mouse", 2900, 0)]


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(product_app, "PRICING_ITERATIONS", 10)
    monkeypatch.setattr(product_app, "fetch_products", lambda: ROWS)
    monkeypatch.setattr(product_app, "fetch_product",
                        lambda pid: next((r for r in ROWS if r[0] == pid), None))
    return product_app.app.test_client()


def test_price_with_tax_adds_17_percent():
    assert product_app.price_with_tax(1000) == 1170.0


def test_price_with_tax_rounds_to_two_decimals():
    assert product_app.price_with_tax(99.99, rate=0.17) == 116.99


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json()["service"] == "product-service"


def test_list_products_returns_all_rows(client):
    data = client.get("/products").get_json()
    assert [p["name"] for p in data] == ["Mechanical Keyboard", "Wireless Mouse"]
    assert data[0]["price_with_tax"] == 9945.0
    assert data[1]["in_stock"] is False


def test_get_unknown_product_returns_404(client):
    response = client.get("/products/99")
    assert response.status_code == 404


def test_reserve_rejects_invalid_quantity(client):
    response = client.post("/products/1/reserve", json={"quantity": 0})
    assert response.status_code == 400


def test_reserve_reports_insufficient_stock(client, monkeypatch):
    monkeypatch.setattr(product_app, "reserve_stock", lambda pid, qty: None)
    response = client.post("/products/2/reserve", json={"quantity": 1})
    assert response.status_code == 409


def test_reserve_success_returns_updated_stock(client, monkeypatch):
    monkeypatch.setattr(product_app, "reserve_stock", lambda pid, qty: (1, "Mechanical Keyboard", 8500, 38))
    response = client.post("/products/1/reserve", json={"quantity": 2})
    assert response.status_code == 200
    assert response.get_json()["stock"] == 38


def test_metrics_endpoint_is_exposed(client):
    client.get("/health")
    response = client.get("/metrics")
    assert response.status_code == 200
    assert b"flask_http_request_total" in response.data
