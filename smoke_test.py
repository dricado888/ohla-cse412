"""
Runs every main flow of the app against the real database, then resets it.

    python smoke_test.py

Each check prints PASS or FAIL with the message the app showed.
"""
import html
import re
import sys

import db
import reset_db
from app import app

client = app.test_client()
failures = 0


def messages(response):
    page = response.get_data(as_text=True)
    found = re.findall(r'<div class="flash (?:success|error)"[^>]*>(.*?)</div>', page, re.S)
    return " | ".join(html.unescape(m).strip() for m in found)


def check(name, response, expect):
    global failures
    msg = messages(response)
    ok = response.status_code == 200 and expect.lower() in msg.lower()
    failures += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {name}: {msg or response.status_code}")


def post(url, data=None):
    return client.post(url, data=data or {}, follow_redirects=True)


def sign_in(user_id):
    post("/login", {"user_id": user_id})


reset_db.main()
print()

# --- customer: Emily Carter (9) ---------------------------------------------
sign_in(9)
page = client.get("/discover?category=drink").get_data(as_text=True)
ok = "Horchata" in page and "Street Tacos" not in page
failures += not ok
print(f"{'PASS' if ok else 'FAIL'}  search with a category filter shows only drinks")
check("add to cart", post("/cart/add", {"product_id": 2, "variant_name": "Large", "vendor_id": 1,
      "location_name": "Downtown Weekdays", "product_name": "Horchata", "amount": 2}), "Added 2")
post("/cart/add", {"product_id": 10, "variant_name": "Small", "vendor_id": 6,
     "location_name": "University Park Corner", "product_name": "Masala Chai", "amount": 1})
check("place order from two vendors", post("/checkout", {"method": "card"}), "split into 2 vendor orders")
post("/cart/add", {"product_id": 1, "variant_name": "Veggie", "vendor_id": 1,
     "location_name": "Downtown Weekdays", "product_name": "Street Tacos", "amount": 999})
check("stock trigger blocks a big order", post("/checkout", {"method": "card"}), "Not enough stock")
post("/cart/remove", {"key": "1|Veggie|1|Downtown Weekdays"})
newest = db.one("SELECT MAX(order_id) AS id FROM vendor_order")["id"]
check("cancel an order", post(f"/orders/{newest}/cancel"), "went back into stock")
check("duplicate email on sign up", post("/signup", {"name": "X", "email": "maria.lopez@example.com"}),
      "already used")

# --- vendor: Maria Lopez (1), Tacos El Sol ----------------------------------
sign_in(1)
check("advance an order", post("/vendor/orders/19/status", {"current": "placed", "action": "advance"}),
      "now preparing")
horchata = {"product_id": 2, "variant_name": "Large", "location_name": "Downtown Weekdays",
            "product_name": "Horchata"}
check("negative stock is refused", post("/vendor/listings/update",
      {**horchata, "quantity": -5, "price": "4.50", "visibility": "exact"}), "can't be negative")
check("update a price", post("/vendor/listings/update",
      {**horchata, "quantity": 30, "price": "5.00", "visibility": "exact"}), "Saved")
check("delete a listing with order history", post("/vendor/listings/delete", horchata), "past orders")
check("add a listing", post("/vendor/listings/add", {"variant": "2|Large", "location_name": "DTLA Night Market Booth",
      "quantity": 20, "price": "", "visibility": "exact"}), "Now selling")
check("add the same listing again", post("/vendor/listings/add", {"variant": "2|Large",
      "location_name": "DTLA Night Market Booth", "quantity": 5, "price": "", "visibility": "exact"}), "already listed")
check("delete that listing", post("/vendor/listings/delete", {"product_id": 2, "variant_name": "Large",
      "location_name": "DTLA Night Market Booth", "product_name": "Horchata"}), "Removed")
check("add a product", post("/vendor/products/add", {"name": "Agua de Jamaica", "category": "drink",
      "variant_name": "Large", "unit_of_measure": "each", "base_price": "4.00"}), "Added Agua de Jamaica")
check("walk-up sale", post("/vendor/walkup", {"location": "Venice Saturdays", "amt|1|Al Pastor": "3",
      "method": "cash"}), "Walk-up sale recorded")

# --- admin: Olivia Chen (14) -------------------------------------------------
sign_in(14)
check("market with bad dates is refused", post("/admin/markets/add", {"name": "Bad", "market_type": "event",
      "address": "x", "start_date": "2026-12-10", "end_date": "2026-12-01", "open_time": "09:00",
      "close_time": "14:00"}), "end date")
check("delete a market", post("/admin/markets/4/delete"), "were kept")
kept = db.one("SELECT COUNT(*) AS n FROM selling_location WHERE location_name = 'DTLA Night Market Booth' "
              "AND market_id IS NULL")["n"]
print(f"{'PASS' if kept == 2 else 'FAIL'}  locations survive the market delete: {kept} of 2")
failures += kept != 2

print("\nresetting the database so it's clean again\n")
reset_db.main()
print(f"\n{'All checks passed.' if not failures else f'{failures} check(s) failed.'}")
sys.exit(1 if failures else 0)
