"""Exercise the actual production Docker image against a disposable SQLite database."""

import os
import re
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

BASE = os.environ.get("SMOKE_URL", "http://127.0.0.1:10000")
if urlsplit(BASE).hostname not in ("127.0.0.1", "localhost", "::1"):
    raise RuntimeError("Browser smoke tests require a local disposable service")
shots = Path("test-screenshots")
shots.mkdir(exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(BASE)
    expect(page.locator(".product")).to_have_count(48, timeout=20000)
    page.screenshot(path=str(shots / "storefront-desktop.png"), animations="disabled")
    page.locator(".product").first.locator(".add-product").click()
    dialog = page.get_by_role("dialog", name="Choose product")
    expect(dialog).to_be_visible()
    page.screenshot(path=str(shots / "product-details.png"), animations="disabled")
    dialog.get_by_role("button", name=re.compile("Add to cart")).click()
    page.locator(".cart-button").click()
    cart = page.get_by_role("dialog", name="Your cart")
    expect(cart).to_be_visible()
    cart.get_by_role("button", name="Prepare order PDF").click()
    link = cart.get_by_role("link", name=re.compile("Download PDF", re.I))
    expect(link).to_be_visible(timeout=20000)
    page.screenshot(path=str(shots / "cart.png"), animations="disabled")
    response = page.request.get(BASE + link.get_attribute("href"))
    assert response.ok and response.body().startswith(b"%PDF")
    page.goto(BASE + "/#admin")
    page.get_by_label("Password", exact=True).fill(os.environ["SMOKE_ADMIN_PASSWORD"])
    page.get_by_role("button", name="Sign in").click()
    expect(page.locator(".admin-product-card")).to_have_count(12, timeout=20000)
    page.screenshot(path=str(shots / "admin-desktop.png"), animations="disabled")
    page.get_by_role("button", name="Next →").click()
    expect(page.get_by_text("Page 2 of 4", exact=True)).to_be_visible()
    page.get_by_label("Search products").fill("zz-nonexistent")
    expect(page.get_by_text("No products match your filters.")).to_be_visible()
    page.get_by_label("Search products").fill("")
    expect(page.locator(".admin-product-card")).to_have_count(12)
    page.locator(".admin-product-card").first.get_by_role(
        "button", name=re.compile("^Edit ")
    ).click()
    expect(page.get_by_role("button", name="Save product")).to_be_visible()
    page.screenshot(path=str(shots / "admin-edit.png"), animations="disabled")
    page.get_by_role("button", name="Save product").click()
    expect(page.get_by_role("button", name="Save product")).to_have_count(0)
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), (
        "Admin horizontal overflow"
    )
    expect(page.locator(".admin-product-card").first).to_be_visible()
    page.screenshot(path=str(shots / "admin-mobile.png"), animations="disabled")
    page.get_by_role("button", name="Sign out").click()
    expect(page.get_by_role("button", name="Sign in")).to_be_visible()
    page.goto(BASE)
    expect(page.locator(".product")).to_have_count(48)
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), (
        "Storefront horizontal overflow"
    )
    page.screenshot(path=str(shots / "storefront-mobile.png"), animations="disabled")
    assert not errors, errors
    browser.close()
print(
    "Browser smoke: storefront, cart PDF, admin login, paging, filtering, edit and mobile layout passed"
)
