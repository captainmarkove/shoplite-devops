"""Frontend service: web UI that combines the product and order services."""
import os

import requests
from flask import Flask, redirect, render_template_string, request, url_for
from prometheus_flask_exporter import PrometheusMetrics

APP_VERSION = os.environ.get("APP_VERSION", "1.0")
PRODUCT_SERVICE_URL = os.environ.get("PRODUCT_SERVICE_URL", "http://product-service:5001")
ORDER_SERVICE_URL = os.environ.get("ORDER_SERVICE_URL", "http://order-service:5002")
POD_NAME = os.environ.get("HOSTNAME", "local")

app = Flask(__name__)
metrics = PrometheusMetrics(app, group_by="endpoint")
metrics.info("shoplite_app_info", "Application information",
             service="frontend", version=APP_VERSION)

LAYOUT = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>ShopLite{% if title %} - {{ title }}{% endif %}</title>
  <style>
    body { font-family: Arial, sans-serif; margin: 0; background: #f4f6fb; color: #1a1f36; }
    header { background: #0A2463; color: #fff; padding: 14px 32px; display: flex;
             justify-content: space-between; align-items: center; }
    header a { color: #fff; margin-left: 18px; text-decoration: none; }
    main { max-width: 900px; margin: 24px auto; padding: 0 16px; }
    .grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }
    .card { background: #fff; border-radius: 8px; padding: 16px; box-shadow: 0 1px 3px #0002; }
    .price { color: #1F5FD6; font-weight: bold; }
    .alert { padding: 12px 16px; border-radius: 6px; margin-bottom: 16px; }
    .success { background: #e3f6e8; color: #17603a; }
    .error { background: #fde8e8; color: #9b1c1c; }
    table { width: 100%; border-collapse: collapse; background: #fff; }
    th, td { padding: 8px 10px; border-bottom: 1px solid #e3e8f2; text-align: left; }
    footer { text-align: center; color: #6b7280; font-size: 12px; margin: 32px 0; }
  </style>
</head>
<body>
  <header>
    <strong id="brand">ShopLite</strong>
    <nav><a href="/" id="nav-home">Products</a><a href="/orders" id="nav-orders">Orders</a>
      <a href="/status" id="nav-status">Service status</a></nav>
  </header>
  <main>{{ body|safe }}</main>
  <footer id="version">ShopLite version {{ version }} | served by {{ pod }}</footer>
</body>
</html>"""

HOME = """<h1 id="heading">Products</h1>
{% if error %}<div class="alert error" id="error">{{ error }}</div>{% endif %}
<div class="grid" id="product-list">
{% for p in products %}
  <div class="card product-card">
    <h3><a class="product-link" href="/product/{{ p.id }}">{{ p.name }}</a></h3>
    <p class="price">PKR {{ "{:,.2f}".format(p.price_with_tax) }}</p>
    <p class="stock">In stock: {{ p.stock }}</p>
  </div>
{% endfor %}
</div>"""

PRODUCT = """<h1 id="product-name">{{ p.name }}</h1>
{% if error %}<div class="alert error" id="error">{{ error }}</div>{% endif %}
<div class="card">
  <p>Price: PKR {{ "{:,.2f}".format(p.price) }}</p>
  <p class="price" id="price-with-tax">Price incl. tax: PKR {{ "{:,.2f}".format(p.price_with_tax) }}</p>
  <p id="stock">In stock: {{ p.stock }}</p>
  <form method="post" action="/order" id="order-form">
    <input type="hidden" name="product_id" value="{{ p.id }}">
    <label>Your name <input id="customer" name="customer" type="text" required></label>
    <label>Quantity <input id="quantity" name="quantity" type="number" value="1"></label>
    <button id="order-btn" type="submit">Place order</button>
  </form>
</div>"""

ORDERS = """<h1 id="heading">Orders</h1>
{% if placed %}<div class="alert success" id="success">Order #{{ placed }} placed successfully.</div>{% endif %}
<table id="orders-table">
  <tr><th>Order</th><th>Customer</th><th>Product</th><th>Qty</th><th>Total (PKR)</th><th>Time</th></tr>
  {% for o in orders %}
  <tr class="order-row"><td>#{{ o.id }}</td><td class="customer">{{ o.customer }}</td>
    <td>{{ o.product_name }}</td><td>{{ o.quantity }}</td>
    <td>{{ "{:,.2f}".format(o.total) }}</td><td>{{ o.created_at }}</td></tr>
  {% endfor %}
</table>"""

STATUS = """<h1 id="heading">Service status</h1>
<table id="status-table">
  <tr><th>Component</th><th>Status</th><th>Detail</th></tr>
  {% for name, ok, detail in checks %}
  <tr class="status-row"><td>{{ name }}</td>
    <td class="state">{{ "UP" if ok else "DOWN" }}</td><td>{{ detail }}</td></tr>
  {% endfor %}
</table>"""


class ServiceError(Exception):
    pass


def api_get(url):
    try:
        response = requests.get(url, timeout=5)
    except requests.RequestException as error:
        raise ServiceError(f"cannot reach {url}") from error
    try:
        data = response.json()
    except ValueError as error:
        raise ServiceError(f"invalid response from {url}") from error
    if response.status_code >= 400:
        raise ServiceError(data.get("error", "service error"))
    return data


def api_post(url, payload):
    try:
        response = requests.post(url, json=payload, timeout=5)
    except requests.RequestException as error:
        raise ServiceError(f"cannot reach {url}") from error
    try:
        return response.status_code, response.json()
    except ValueError as error:
        raise ServiceError(f"invalid response from {url}") from error


def page(template, title="", **context):
    body = render_template_string(template, **context)
    return render_template_string(LAYOUT, body=body, title=title,
                                  version=APP_VERSION, pod=POD_NAME)


@app.route("/health")
def health():
    return {"status": "ok", "service": "frontend", "version": APP_VERSION}


@app.route("/")
def home():
    try:
        products = api_get(f"{PRODUCT_SERVICE_URL}/products")
        return page(HOME, products=products, error=None)
    except ServiceError as error:
        return page(HOME, products=[], error=str(error)), 503


@app.route("/product/<int:product_id>")
def product(product_id):
    try:
        item = api_get(f"{PRODUCT_SERVICE_URL}/products/{product_id}")
    except ServiceError as error:
        return page(HOME, products=[], error=str(error)), 404
    return page(PRODUCT, title=item["name"], p=item, error=request.args.get("error"))


@app.route("/order", methods=["POST"])
def place_order():
    product_id = request.form.get("product_id", "")
    payload = {
        "product_id": product_id,
        "quantity": request.form.get("quantity", ""),
        "customer": request.form.get("customer", ""),
    }
    try:
        status, body = api_post(f"{ORDER_SERVICE_URL}/orders", payload)
    except ServiceError as error:
        return redirect(url_for("product", product_id=product_id, error=str(error)))
    if status != 201:
        return redirect(url_for("product", product_id=product_id, error=body.get("error")))
    return redirect(url_for("orders", placed=body["id"]))


@app.route("/orders")
def orders():
    try:
        items = api_get(f"{ORDER_SERVICE_URL}/orders")
    except ServiceError:
        items = []
    return page(ORDERS, title="Orders", orders=items, placed=request.args.get("placed"))


@app.route("/status")
def status():
    checks = [("frontend", True, f"version {APP_VERSION}")]
    for name, base in (("product-service", PRODUCT_SERVICE_URL), ("order-service", ORDER_SERVICE_URL)):
        try:
            data = api_get(f"{base}/ready")
            checks.append((name, True, f"database {data.get('database', 'unknown')}"))
        except ServiceError as error:
            checks.append((name, False, str(error)))
    return page(STATUS, title="Status", checks=checks)
