import datetime

import pytest
import requests

import app as order_app

PRODUCT = {"id": 1, "name": "Mechanical Keyboard", "price": 8500.0,
           "price_with_tax": 9945.0, "stock": 38}


@pytest.fixture
def client():
    return order_app.app.test_client()


def test_validate_order_accepts_valid_payload():
    order, error = order_app.validate_order({"product_id": "1", "quantity": "2", "customer": " Ali "})
    assert error is None
    assert order == {"customer": "Ali", "product_id": 1, "quantity": 2}


@pytest.mark.parametrize("payload, message", [
    ({"product_id": "x", "quantity": 1, "customer": "Ali"}, "must be integers"),
    ({"product_id": 1, "quantity": 1, "customer": ""}, "customer name is required"),
    ({"product_id": 1, "quantity": 0, "customer": "Ali"}, "between 1 and 10"),
    ({"product_id": 1, "quantity": 11, "customer": "Ali"}, "between 1 and 10"),
])
def test_validate_order_rejects_bad_input(payload, message):
    order, error = order_app.validate_order(payload)
    assert order is None
    assert message in error


def test_create_order_rejects_invalid_payload(client):
    response = client.post("/orders", json={"product_id": 1, "quantity": 0, "customer": "Ali"})
    assert response.status_code == 400


def test_create_order_success(client, monkeypatch):
    monkeypatch.setattr(order_app, "reserve_with_product_service", lambda pid, qty: (PRODUCT, None, 200))

    def fake_save(order, product):
        return {**order, "id": 7, "product_name": product["name"],
                "total": round(product["price_with_tax"] * order["quantity"], 2),
                "created_at": datetime.datetime(2026, 12, 17).isoformat()}

    monkeypatch.setattr(order_app, "save_order", fake_save)
    response = client.post("/orders", json={"product_id": 1, "quantity": 2, "customer": "Ali"})
    assert response.status_code == 201
    body = response.get_json()
    assert body["id"] == 7
    assert body["total"] == 19890.0


def test_create_order_passes_through_stock_error(client, monkeypatch):
    monkeypatch.setattr(order_app, "reserve_with_product_service",
                        lambda pid, qty: (None, "insufficient stock", 409))
    response = client.post("/orders", json={"product_id": 1, "quantity": 5, "customer": "Ali"})
    assert response.status_code == 409
    assert response.get_json()["error"] == "insufficient stock"


def test_create_order_when_product_service_down(client, monkeypatch):
    def unreachable(pid, qty):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(order_app, "reserve_with_product_service", unreachable)
    response = client.post("/orders", json={"product_id": 1, "quantity": 1, "customer": "Ali"})
    assert response.status_code == 503


def test_health(client):
    assert client.get("/health").get_json()["service"] == "order-service"
