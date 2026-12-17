"""Order service: validates orders with the product service and stores them."""
import os
import time

import psycopg2
import requests
from flask import Flask, jsonify, request
from prometheus_flask_exporter import PrometheusMetrics

APP_VERSION = os.environ.get("APP_VERSION", "1.0")
PRODUCT_SERVICE_URL = os.environ.get("PRODUCT_SERVICE_URL", "http://product-service:5001")
MAX_QUANTITY = 10

DB_SETTINGS = {
    "host": os.environ.get("DB_HOST", "postgres"),
    "port": int(os.environ.get("DB_PORT", "5432")),
    "dbname": os.environ.get("DB_NAME", "shopdb"),
    "user": os.environ.get("DB_USER", "shop"),
    "password": os.environ.get("DB_PASSWORD", "shoppass"),
}

app = Flask(__name__)
metrics = PrometheusMetrics(app, group_by="endpoint")
metrics.info("shoplite_app_info", "Application information",
             service="order-service", version=APP_VERSION)


def get_connection(retries=30):
    last_error = None
    for _ in range(retries):
        try:
            return psycopg2.connect(**DB_SETTINGS)
        except psycopg2.OperationalError as error:
            last_error = error
            time.sleep(1)
    raise last_error


def init_db():
    conn = get_connection()
    with conn, conn.cursor() as cur:
        cur.execute(
            "CREATE TABLE IF NOT EXISTS orders ("
            "id SERIAL PRIMARY KEY, product_id INTEGER NOT NULL, "
            "product_name VARCHAR(100) NOT NULL, quantity INTEGER NOT NULL, "
            "total NUMERIC(12, 2) NOT NULL, customer VARCHAR(80) NOT NULL, "
            "created_at TIMESTAMP NOT NULL DEFAULT NOW())"
        )
    conn.close()


def validate_order(payload):
    """Return (order, error). The order dict is normalised when valid."""
    customer = str(payload.get("customer", "")).strip()
    try:
        product_id = int(payload.get("product_id"))
        quantity = int(payload.get("quantity"))
    except (TypeError, ValueError):
        return None, "product_id and quantity must be integers"
    if not customer:
        return None, "customer name is required"
    if len(customer) > 80:
        return None, "customer name is too long"
    if quantity < 1 or quantity > MAX_QUANTITY:
        return None, f"quantity must be between 1 and {MAX_QUANTITY}"
    return {"customer": customer, "product_id": product_id, "quantity": quantity}, None


def reserve_with_product_service(product_id, quantity):
    """Ask the product service to reserve stock. Returns (product, error, status)."""
    response = requests.post(
        f"{PRODUCT_SERVICE_URL}/products/{product_id}/reserve",
        json={"quantity": quantity},
        timeout=5,
    )
    if response.status_code == 200:
        return response.json(), None, 200
    return None, response.json().get("error", "product service error"), response.status_code


def save_order(order, product):
    total = round(product["price_with_tax"] * order["quantity"], 2)
    conn = get_connection()
    with conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO orders (product_id, product_name, quantity, total, customer) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING id, created_at",
            (order["product_id"], product["name"], order["quantity"], total, order["customer"]),
        )
        order_id, created_at = cur.fetchone()
    conn.close()
    return {**order, "id": order_id, "product_name": product["name"], "total": total,
            "created_at": created_at.isoformat(timespec="seconds")}


def fetch_orders(limit=50):
    conn = get_connection()
    with conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, product_id, product_name, quantity, total, customer, created_at "
            "FROM orders ORDER BY id DESC LIMIT %s",
            (limit,),
        )
        rows = cur.fetchall()
    conn.close()
    return [
        {"id": r[0], "product_id": r[1], "product_name": r[2], "quantity": r[3],
         "total": float(r[4]), "customer": r[5], "created_at": r[6].isoformat(timespec="seconds")}
        for r in rows
    ]


@app.route("/health")
def health():
    return {"status": "ok", "service": "order-service", "version": APP_VERSION}


@app.route("/ready")
def ready():
    conn = get_connection(retries=1)
    with conn, conn.cursor() as cur:
        cur.execute("SELECT 1")
    conn.close()
    return {"status": "ready", "database": "connected"}


@app.route("/orders", methods=["GET"])
def list_orders():
    return jsonify(fetch_orders())


@app.route("/orders", methods=["POST"])
def create_order():
    order, error = validate_order(request.get_json(silent=True) or {})
    if error:
        return {"error": error}, 400
    try:
        product, error, status = reserve_with_product_service(order["product_id"], order["quantity"])
    except requests.RequestException:
        return {"error": "product service unavailable"}, 503
    if error:
        return {"error": error}, status
    return save_order(order, product), 201


if os.environ.get("INIT_DB", "1") == "1":
    init_db()
