"""Shared Selenium fixtures. A screenshot is saved for every failed test."""
import os
import re

import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service

BASE_URL = os.environ.get("BASE_URL", "http://frontend:5000").rstrip("/")
REPORT_DIR = os.environ.get("REPORT_DIR", "/reports")
SCREENSHOT_DIR = os.path.join(REPORT_DIR, "screenshots")


@pytest.fixture(scope="session")
def base_url():
    return BASE_URL


@pytest.fixture
def driver():
    options = Options()
    binary = os.environ.get("CHROME_BINARY", "/usr/bin/chromium")
    if os.path.exists(binary):
        options.binary_location = binary
    for arg in ("--headless=new", "--no-sandbox", "--disable-dev-shm-usage", "--window-size=1366,900"):
        options.add_argument(arg)
    driver_path = os.environ.get("CHROMEDRIVER", "/usr/bin/chromedriver")
    service = Service(driver_path) if os.path.exists(driver_path) else Service()
    browser = webdriver.Chrome(service=service, options=options)
    browser.implicitly_wait(5)
    yield browser
    browser.quit()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when != "call" or not report.failed:
        return
    browser = item.funcargs.get("driver")
    if browser is None:
        return
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    name = re.sub(r"[^A-Za-z0-9_.-]", "_", item.nodeid.split("::")[-1])
    path = os.path.join(SCREENSHOT_DIR, f"{name}.png")
    browser.save_screenshot(path)
    report.sections.append(("screenshot", path))
    html_plugin = item.config.pluginmanager.getplugin("html")
    if html_plugin is not None:
        extras = getattr(report, "extras", [])
        extras.append(html_plugin.extras.png(browser.get_screenshot_as_base64()))
        extras.append(html_plugin.extras.url(browser.current_url))
        report.extras = extras
