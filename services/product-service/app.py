"""Product service: owns the product catalogue and stock levels."""
import hashlib
import os
import time

import psycopg2
from flask import Flask, abort, jsonify, request
from prometheus_flask_exporter import PrometheusMetrics

APP_VERSION = os.environ.get("APP_VERSION", "1.0")
TAX_RATE = float(os.environ.get("TAX_RATE", "0.17"))
# CPU cost of the pricing calculation per product (PBKDF2 rounds). It makes the
# CPU load of this service grow with traffic so that autoscaling can be observed.
PRICING_ITERATIONS = int(os.environ.get("PRICING_ITERATIONS", "3000"))

DB_SETTINGS = {
    "host": os.environ.get("DB_HOST", "postgres"),
    "port": int(os.environ.get("DB_PORT", "5432")),
    "dbname": os.environ.get("DB_NAME", "shopdb"),
    "user": os.environ.get("DB_USER", "shop"),
    "password": os.environ.get("DB_PASSWORD", "shoppass"),
}

SEED_PRODUCTS = [
    ("Mechanical Keyboard", 8500, 40),
    ("Wireless Mouse", 2900, 60),
    ("27-inch Monitor", 52000, 15),
    ("USB-C Docking Station", 14500, 25),
    ("Noise Cancelling Headphones", 18900, 30),
    ("1TB NVMe SSD", 16800, 35),
]

app = Flask(__name__)
metrics = PrometheusMetrics(app, group_by="endpoint")
metrics.info("shoplite_app_info", "Application information",
             service="product-service", version=APP_VERSION)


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
            "CREATE TABLE IF NOT EXISTS products ("
            "id SERIAL PRIMARY KEY, name VARCHAR(100) UNIQUE NOT NULL, "
            "price NUMERIC(10, 2) NOT NULL, stock INTEGER NOT NULL CHECK (stock >= 0))"
        )
        cur.execute("SELECT COUNT(*) FROM products")
        if cur.fetchone()[0] == 0:
            cur.executemany(
                "INSERT INTO products (name, price, stock) VALUES (%s, %s, %s) "
                "ON CONFLICT (name) DO NOTHING",
                SEED_PRODUCTS,
            )
    conn.close()


def price_with_tax(price, rate=TAX_RATE):
    """Return the customer price including sales tax, rounded to 2 decimals."""
    return round(float(price) * (1 + rate), 2)


def pricing_signature(product_id, price):
    """Simulated pricing-engine work: a CPU-bound hash over the product price."""
    data = f"{product_id}:{price}".encode()
    return hashlib.pbkdf2_hmac("sha256", data, b"shoplite", PRICING_ITERATIONS).hex()[:12]


def to_dict(row):
    product_id, name, price, stock = row
    return {
        "id": product_id,
        "name": name,
        "price": float(price),
        "price_with_tax": price_with_tax(price),
        "stock": stock,
        "in_stock": stock > 0,
        "pricing_ref": pricing_signature(product_id, price),
    }


def fetch_products():
    conn = get_connection()
    with conn, conn.cursor() as cur:
        cur.execute("SELECT id, name, price, stock FROM products ORDER BY id")
        rows = cur.fetchall()
    conn.close()
    return rows


def fetch_product(product_id):
    conn = get_connection()
    with conn, conn.cursor() as cur:
        cur.execute("SELECT id, name, price, stock FROM products WHERE id = %s", (product_id,))
        row = cur.fetchone()
    conn.close()
    return row


def reserve_stock(product_id, quantity):
    """Atomically decrease stock. Returns the updated row, or None if not enough stock."""
    conn = get_connection()
    with conn, conn.cursor() as cur:
        cur.execute(
            "UPDATE products SET stock = stock - %s WHERE id = %s AND stock >= %s "
            "RETURNING id, name, price, stock",
            (quantity, product_id, quantity),
        )
        row = cur.fetchone()
    conn.close()
    return row


@app.route("/health")
def health():
    return {"status": "ok", "service": "product-service", "version": APP_VERSION}


@app.route("/ready")
def ready():
    conn = get_connection(retries=1)
    with conn, conn.cursor() as cur:
        cur.execute("SELECT 1")
    conn.close()
    return {"status": "ready", "database": "connected"}


@app.route("/products")
def list_products():
    return jsonify([to_dict(row) for row in fetch_products()])


@app.route("/products/<int:product_id>")
def get_product(product_id):
    row = fetch_product(product_id)
    if row is None:
        abort(404, description="product not found")
    return to_dict(row)


@app.route("/products/<int:product_id>/reserve", methods=["POST"])
def reserve(product_id):
    payload = request.get_json(silent=True) or {}
    quantity = payload.get("quantity")
    if not isinstance(quantity, int) or quantity < 1:
        return {"error": "quantity must be a positive integer"}, 400
    if fetch_product(product_id) is None:
        return {"error": "product not found"}, 404
    row = reserve_stock(product_id, quantity)
    if row is None:
        return {"error": "insufficient stock"}, 409
    return to_dict(row)


@app.errorhandler(404)
def not_found(error):
    return {"error": error.description}, 404


if os.environ.get("INIT_DB", "1") == "1":
    init_db()
