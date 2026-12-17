"""Locust user behaviour for ShopLite: browse, view products, place orders."""
import random

from locust import HttpUser, between, task

PRODUCT_IDS = [1, 2, 3, 4, 5, 6]


class Shopper(HttpUser):
    wait_time = between(0.5, 1.5)

    @task(6)
    def browse_catalogue(self):
        self.client.get("/", name="GET /")

    @task(3)
    def view_product(self):
        self.client.get(f"/product/{random.choice(PRODUCT_IDS)}", name="GET /product/[id]")

    @task(1)
    def view_orders(self):
        self.client.get("/orders", name="GET /orders")
