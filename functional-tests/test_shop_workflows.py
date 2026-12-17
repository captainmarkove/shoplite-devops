"""Selenium functional tests for the ShopLite user workflows."""
import uuid

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


def open_first_product(driver, base_url):
    driver.get(base_url + "/")
    driver.find_elements(By.CSS_SELECTOR, ".product-link")[0].click()
    WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.ID, "order-form")))


def stock_value(driver):
    return int(driver.find_element(By.ID, "stock").text.split(":")[1])


def place_order(driver, customer, quantity):
    driver.find_element(By.ID, "customer").send_keys(customer)
    qty = driver.find_element(By.ID, "quantity")
    qty.clear()
    qty.send_keys(str(quantity))
    driver.find_element(By.ID, "order-btn").click()


def test_home_page_lists_products(driver, base_url):
    driver.get(base_url + "/")
    assert driver.title == "ShopLite Store"
    assert driver.find_element(By.ID, "heading").text == "Products"
    cards = driver.find_elements(By.CSS_SELECTOR, ".product-card")
    assert len(cards) >= 5
    assert all("PKR" in card.text for card in cards)


def test_product_detail_shows_price_with_tax(driver, base_url):
    open_first_product(driver, base_url)
    assert driver.find_element(By.ID, "product-name").text
    assert "Price incl. tax: PKR" in driver.find_element(By.ID, "price-with-tax").text


def test_place_order_workflow(driver, base_url):
    customer = "Selenium " + uuid.uuid4().hex[:6]
    open_first_product(driver, base_url)
    place_order(driver, customer, 1)
    success = WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.ID, "success")))
    assert "placed successfully" in success.text
    customers = [c.text for c in driver.find_elements(By.CSS_SELECTOR, ".order-row .customer")]
    assert customer in customers


def test_order_reduces_stock(driver, base_url):
    open_first_product(driver, base_url)
    before = stock_value(driver)
    product_url = driver.current_url
    place_order(driver, "Stock check " + uuid.uuid4().hex[:4], 2)
    WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.ID, "success")))
    driver.get(product_url)
    assert stock_value(driver) == before - 2


def test_invalid_quantity_is_rejected(driver, base_url):
    open_first_product(driver, base_url)
    place_order(driver, "Invalid qty", 0)
    error = WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.ID, "error")))
    assert "quantity must be between 1 and 10" in error.text


def test_service_status_page_reports_all_services_up(driver, base_url):
    driver.get(base_url + "/status")
    states = [s.text for s in driver.find_elements(By.CSS_SELECTOR, ".status-row .state")]
    assert states == ["UP", "UP", "UP"]
