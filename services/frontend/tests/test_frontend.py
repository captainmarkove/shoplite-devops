import pytest

import app as frontend

PRODUCTS = [
    {"id": 1, "name": "Mechanical Keyboard", "price": 8500.0, "price_with_tax": 9945.0, "stock": 40},
    {"id": 2, "name": "Wireless Mouse", "price": 2900.0, "price_with_tax": 3393.0, "stock": 60},
]
ORDERS = [{"id": 3, "product_id": 1, "product_name": "Mechanical Keyboard", "quantity": 1,
           "total": 9945.0, "customer": "Ali", "created_at": "2026-12-17T10:00:00"}]


def fake_get(url):
    if url.endswith("/products"):
        return PRODUCTS
    if "/products/" in url:
        product_id = int(url.rsplit("/", 1)[1])
        for product in PRODUCTS:
            if product["id"] == product_id:
                return product
        raise frontend.ServiceError("product not found")
    if url.endswith("/orders"):
        return ORDERS
    if url.endswith("/ready"):
        return {"status": "ready", "database": "connected"}
    raise AssertionError(url)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(frontend, "api_get", fake_get)
    return frontend.app.test_client()


def test_home_lists_products(client):
    html = client.get("/").get_data(as_text=True)
    assert "Mechanical Keyboard" in html
    assert "PKR 9,945.00" in html


def test_home_shows_error_when_product_service_down(monkeypatch):
    def down(url):
        raise frontend.ServiceError("cannot reach product-service")

    monkeypatch.setattr(frontend, "api_get", down)
    response = frontend.app.test_client().get("/")
    assert response.status_code == 503
    assert "cannot reach product-service" in response.get_data(as_text=True)


def test_product_page_shows_order_form(client):
    html = client.get("/product/2").get_data(as_text=True)
    assert 'id="order-form"' in html
    assert "Wireless Mouse" in html


def test_successful_order_redirects_to_orders(client, monkeypatch):
    monkeypatch.setattr(frontend, "api_post", lambda url, payload: (201, {"id": 3}))
    response = client.post("/order", data={"product_id": "1", "quantity": "1", "customer": "Ali"})
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/orders?placed=3")


def test_failed_order_redirects_back_with_error(client, monkeypatch):
    monkeypatch.setattr(frontend, "api_post", lambda url, payload: (409, {"error": "insufficient stock"}))
    response = client.post("/order", data={"product_id": "1", "quantity": "9", "customer": "Ali"})
    assert response.status_code == 302
    assert "error=insufficient+stock" in response.headers["Location"]


def test_orders_page_lists_orders(client):
    html = client.get("/orders?placed=3").get_data(as_text=True)
    assert "Order #3 placed successfully" in html
    assert "Ali" in html


def test_status_page_reports_services_up(client):
    html = client.get("/status").get_data(as_text=True)
    assert html.count(">UP<") == 3
