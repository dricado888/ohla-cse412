"""Customer pages: discover (search with filters), vendor page, cart, checkout, my orders."""
import os
from datetime import datetime, timedelta

import psycopg2
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

import db
import helpers as h

bp = Blueprint("customer", __name__)

# one row per listing, with everything a customer needs to see
LISTING_SELECT = """
    SELECT v.vendor_id, v.business_name, v.vendor_type,
           sl.location_name, sl.address, m.market_id, m.name AS market_name,
           p.product_id, p.name AS product, p.description, p.category,
           l.variant_name, pv.size, pv.unit_of_measure,
           l.price, l.quantity, l.visibility
    FROM listing l
    JOIN product p           ON p.product_id = l.product_id
    JOIN product_variant pv  ON pv.product_id = l.product_id AND pv.variant_name = l.variant_name
    JOIN selling_location sl ON sl.vendor_id = l.vendor_id AND sl.location_name = l.location_name
    JOIN vendor v            ON v.vendor_id = l.vendor_id
    LEFT JOIN market m       ON m.market_id = sl.market_id
"""


# Is each selling location open right now (Los Angeles time)? Opening times come from
# operating_hours (weekly) and from the location's market: every week on the start
# date's weekday when the market has no end date, or every day of a dated event.
# We look 7 days ahead to find the next time it opens. OHLA_CLOCK in .env can set a
# pretend Los Angeles time for demos (blank = the real time).
LOCATION_STATUS = """
    WITH clock AS (SELECT COALESCE(%(clock)s::timestamp, now() AT TIME ZONE 'America/Los_Angeles') AS now_la),
    days AS (
        SELECT d::date AS day
        FROM clock, generate_series(clock.now_la::date, clock.now_la::date + 7, interval '1 day') AS d),
    windows AS (
        SELECT oh.vendor_id, oh.location_name,
               days.day + oh.open_time AS opens, days.day + oh.close_time AS closes
        FROM operating_hours oh
        JOIN days ON EXTRACT(DOW FROM days.day) = oh.day_of_week
        UNION ALL
        SELECT sl.vendor_id, sl.location_name, days.day + m.open_time, days.day + m.close_time
        FROM selling_location sl
        JOIN market m ON m.market_id = sl.market_id
        JOIN days ON days.day >= m.start_date
                 AND ((m.end_date IS NULL AND EXTRACT(DOW FROM days.day) = EXTRACT(DOW FROM m.start_date))
                      OR days.day <= m.end_date))
    SELECT sl.vendor_id, sl.location_name, clock.now_la,
           m.start_date AS m_start, m.end_date AS m_end,
           (SELECT MAX(w.closes) FROM windows w
             WHERE w.vendor_id = sl.vendor_id AND w.location_name = sl.location_name
               AND clock.now_la >= w.opens AND clock.now_la < w.closes) AS open_until,
           (SELECT MIN(w.opens) FROM windows w
             WHERE w.vendor_id = sl.vendor_id AND w.location_name = sl.location_name
               AND w.opens > clock.now_la) AS next_open
    FROM selling_location sl
    CROSS JOIN clock
    LEFT JOIN market m ON m.market_id = sl.market_id
    WHERE %(v)s::int IS NULL OR sl.vendor_id = %(v)s::int
"""


def location_statuses(vendor_id=None):
    """{(vendor_id, location_name): ('open' or 'closed', 'Open now, until 3 PM')}"""
    return {(r["vendor_id"], r["location_name"]): h.open_status(r)
            for r in db.query(LOCATION_STATUS, {"v": vendor_id, "clock": os.getenv("OHLA_CLOCK") or None})}


def group_by_stop(rows):
    """Group listing rows into (vendor, location) 'stops' for display."""
    stops = {}
    for r in rows:
        key = (r["vendor_id"], r["location_name"])
        if key not in stops:
            stops[key] = {**{k: r[k] for k in ("vendor_id", "business_name", "vendor_type",
                                               "location_name", "address", "market_name")},
                          "items": []}
        stops[key]["items"].append(r)
    return list(stops.values())


@bp.route("/discover")
@h.login_required("customer")
def discover():
    f = {
        "q": request.args.get("q", "").strip() or None,
        "market": request.args.get("market") or None,
        "category": request.args.get("category") or None,
        "vtype": request.args.get("vtype") or None,
        "day": request.args.get("day") or None,
        "open": request.args.get("open") == "1",
    }
    rows = db.query(LISTING_SELECT + """
        WHERE l.quantity > 0
          AND (%(market)s::int   IS NULL OR sl.market_id = %(market)s::int)
          AND (%(category)s::text IS NULL OR p.category = %(category)s)
          AND (%(vtype)s::text    IS NULL OR v.vendor_type = %(vtype)s)
          AND (%(q)s::text IS NULL
               OR p.name ILIKE '%%' || %(q)s || '%%'
               OR l.variant_name ILIKE '%%' || %(q)s || '%%'
               OR v.business_name ILIKE '%%' || %(q)s || '%%')
          AND (%(day)s::int IS NULL
               OR EXISTS (SELECT 1 FROM operating_hours oh
                          WHERE oh.vendor_id = sl.vendor_id AND oh.location_name = sl.location_name
                            AND oh.day_of_week = %(day)s::int)
               OR (m.end_date IS NULL AND EXTRACT(DOW FROM m.start_date) = %(day)s::int))
        ORDER BY v.business_name, sl.location_name, p.name, l.price""", f)

    markets = db.query("""
        SELECT m.*, COUNT(sl.location_name) AS stops
        FROM market m LEFT JOIN selling_location sl ON sl.market_id = m.market_id
        GROUP BY m.market_id ORDER BY m.start_date""")
    categories = [r["category"] for r in db.query(
        "SELECT DISTINCT category FROM product WHERE category IS NOT NULL ORDER BY 1")]
    statuses = location_statuses()
    stops = group_by_stop(rows)
    for stop in stops:
        stop["status"] = statuses[(stop["vendor_id"], stop["location_name"])]
    if f["open"]:
        stops = [stop for stop in stops if stop["status"][0] == "open"]
    return render_template("customer/discover.html", stops=stops, f=f, markets=markets,
                           categories=categories, count=sum(len(stop["items"]) for stop in stops))


@bp.route("/vendors/<int:vendor_id>")
@h.login_required("customer")
def vendor_page(vendor_id):
    vendor = db.one("SELECT * FROM vendor WHERE vendor_id = %s", (vendor_id,))
    if not vendor:
        flash("That vendor doesn't exist.", "error")
        return redirect(url_for("customer.discover"))
    locations = db.query("""
        SELECT sl.*, m.name AS market_name, m.open_time AS m_open, m.close_time AS m_close,
               m.start_date AS m_start, m.end_date AS m_end
        FROM selling_location sl LEFT JOIN market m ON m.market_id = sl.market_id
        WHERE sl.vendor_id = %s ORDER BY sl.location_name""", (vendor_id,))
    hours = db.query("""
        SELECT location_name, day_of_week, open_time, close_time FROM operating_hours
        WHERE vendor_id = %s ORDER BY location_name, day_of_week""", (vendor_id,))
    rows = db.query(LISTING_SELECT + " WHERE l.vendor_id = %s ORDER BY sl.location_name, p.name, l.price",
                    (vendor_id,))
    by_loc = {}
    for r in rows:
        by_loc.setdefault(r["location_name"], []).append(r)
    statuses = location_statuses(vendor_id)
    for loc in locations:
        loc["items"] = by_loc.get(loc["location_name"], [])
        loc["hours"] = [x for x in hours if x["location_name"] == loc["location_name"]]
        loc["status"] = statuses[(vendor_id, loc["location_name"])]
    return render_template("customer/vendor.html", vendor=vendor, locations=locations)


# ---------------------------------------------------------------------------
# Cart (kept in the session until checkout)
# ---------------------------------------------------------------------------

def cart_key(pid, variant, vid, loc):
    return f"{pid}|{variant}|{vid}|{loc}"


def load_cart():
    """Turn the session cart into rows with the CURRENT listing price and stock."""
    items = []
    for key, amount in session.get("cart", {}).items():
        pid, variant, vid, loc = key.split("|", 3)
        row = db.one(LISTING_SELECT + """
            WHERE l.product_id = %s AND l.variant_name = %s
              AND l.vendor_id = %s AND l.location_name = %s""", (pid, variant, vid, loc))
        if row:
            row["key"] = key
            row["amount"] = h.to_decimal(amount)
            row["line_total"] = row["amount"] * row["price"]
            items.append(row)
    return items


@bp.route("/cart/add", methods=["POST"])
@h.login_required("customer")
def cart_add():
    f = request.form
    amount = h.to_decimal(f.get("amount", "1"))
    if amount is None or amount <= 0:
        flash("Enter an amount above 0.", "error")
        return redirect(request.referrer or url_for("customer.discover"))
    key = cart_key(f["product_id"], f["variant_name"], f["vendor_id"], f["location_name"])
    cart = session.get("cart", {})
    cart[key] = str(h.to_decimal(cart.get(key, "0")) + amount)
    session["cart"] = cart
    flash(f"Added {h.qty(amount)} × {f['product_name']} ({f['variant_name']}) to your cart.", "success")
    return redirect(request.referrer or url_for("customer.discover"))


@bp.route("/cart/remove", methods=["POST"])
@h.login_required("customer")
def cart_remove():
    cart = session.get("cart", {})
    cart.pop(request.form.get("key"), None)
    session["cart"] = cart
    return redirect(url_for("customer.cart"))


@bp.route("/cart")
@h.login_required("customer")
def cart():
    items = load_cart()
    stops = group_by_stop(items)
    for s in stops:
        s["subtotal"] = sum(i["line_total"] for i in s["items"])
    default_pickup = (datetime.now() + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M")
    return render_template("customer/cart.html", stops=stops,
                           total=sum(i["line_total"] for i in items),
                           default_pickup=default_pickup)


@bp.route("/checkout", methods=["POST"])
@h.login_required("customer")
def checkout():
    """
    Places the order in ONE transaction:
      checkout -> one vendor_order per (vendor, location) -> order_items -> payment.
    The price paid is copied from the listing right now (unit_price_paid), and
    the stock trigger rejects the whole order if anything is short.
    """
    items = load_cart()
    if not items:
        flash("Your cart is empty.", "error")
        return redirect(url_for("customer.cart"))
    method = request.form.get("method", "card")
    pickup = request.form.get("pickup_time") or None

    try:
        with db.transaction() as cur:
            cur.execute("INSERT INTO checkout (customer_id) VALUES (%s) RETURNING checkout_id",
                        (session["user_id"],))
            checkout_id = cur.fetchone()["checkout_id"]

            order_ids = []
            for stop in group_by_stop(items):
                cur.execute("""
                    INSERT INTO vendor_order (checkout_id, vendor_id, location_name, status, channel, pickup_time)
                    VALUES (%s, %s, %s, 'placed', 'online', %s) RETURNING order_id""",
                            (checkout_id, stop["vendor_id"], stop["location_name"], pickup))
                order_id = cur.fetchone()["order_id"]
                order_ids.append(order_id)
                for i in stop["items"]:
                    cur.execute("""
                        INSERT INTO order_item (order_id, product_id, variant_name, vendor_id,
                                                location_name, quantity, unit_price_paid)
                        SELECT %s, product_id, variant_name, vendor_id, location_name, %s, price
                        FROM listing
                        WHERE product_id = %s AND variant_name = %s
                          AND vendor_id = %s AND location_name = %s""",
                                (order_id, i["amount"], i["product_id"], i["variant_name"],
                                 i["vendor_id"], i["location_name"]))

            cur.execute("""
                SELECT SUM(oi.quantity * oi.unit_price_paid) AS total
                FROM vendor_order vo JOIN order_item oi ON oi.order_id = vo.order_id
                WHERE vo.checkout_id = %s""", (checkout_id,))
            total = cur.fetchone()["total"]

            # cash is paid at pickup, so it starts as pending
            cur.execute("""
                INSERT INTO payment (checkout_id, amount, method, status, paid_at)
                VALUES (%s, %s, %s, %s, CASE WHEN %s = 'cash' THEN NULL ELSE now() END)""",
                        (checkout_id, total, method,
                         "pending" if method == "cash" else "completed", method))
    except psycopg2.Error as e:
        flash("Order not placed. " + db.friendly_error(e), "error")
        return redirect(url_for("customer.cart"))

    session["cart"] = {}
    split = f", split into {len(order_ids)} vendor orders" if len(order_ids) > 1 else ""
    flash(f"Order placed: checkout #{checkout_id}, {h.money(total)}{split}.", "success")
    return redirect(url_for("customer.my_orders"))


# ---------------------------------------------------------------------------
# My orders
# ---------------------------------------------------------------------------

@bp.route("/orders")
@h.login_required("customer")
def my_orders():
    checkouts = db.query("""
        SELECT c.checkout_id, c.created_at,
               COALESCE(SUM(oi.quantity * oi.unit_price_paid)
                        FILTER (WHERE vo.status <> 'cancelled'), 0) AS total
        FROM checkout c
        LEFT JOIN vendor_order vo ON vo.checkout_id = c.checkout_id
        LEFT JOIN order_item oi   ON oi.order_id = vo.order_id
        WHERE c.customer_id = %s
        GROUP BY c.checkout_id ORDER BY c.created_at DESC""", (session["user_id"],))
    ids = [c["checkout_id"] for c in checkouts] or [0]

    orders = db.query("""
        SELECT vo.*, v.business_name FROM vendor_order vo JOIN vendor v ON v.vendor_id = vo.vendor_id
        WHERE vo.checkout_id = ANY(%s) ORDER BY vo.order_id""", (ids,))
    items = db.query("""
        SELECT oi.*, p.name AS product, l.price AS price_now
        FROM order_item oi
        JOIN product p ON p.product_id = oi.product_id
        JOIN listing l ON l.product_id = oi.product_id AND l.variant_name = oi.variant_name
                      AND l.vendor_id = oi.vendor_id AND l.location_name = oi.location_name
        WHERE oi.order_id IN (SELECT order_id FROM vendor_order WHERE checkout_id = ANY(%s))
        ORDER BY p.name""", (ids,))
    payments = db.query("SELECT * FROM payment WHERE checkout_id = ANY(%s) ORDER BY payment_id", (ids,))

    for o in orders:
        o["items"] = [i for i in items if i["order_id"] == o["order_id"]]
    for c in checkouts:
        c["orders"] = [o for o in orders if o["checkout_id"] == c["checkout_id"]]
        c["payments"] = [p for p in payments if p["checkout_id"] == c["checkout_id"]]
    return render_template("customer/orders.html", checkouts=checkouts)


@bp.route("/orders/<int:order_id>/cancel", methods=["POST"])
@h.login_required("customer")
def cancel_order(order_id):
    """UPDATE status to cancelled; the restock trigger puts the items back."""
    try:
        changed = db.run("""
            UPDATE vendor_order SET status = 'cancelled'
            WHERE order_id = %s AND status = 'placed'
              AND checkout_id IN (SELECT checkout_id FROM checkout WHERE customer_id = %s)""",
                         (order_id, session["user_id"]))
    except psycopg2.Error as e:
        flash(db.friendly_error(e), "error")
        return redirect(url_for("customer.my_orders"))
    if changed:
        flash(f"Order #{order_id} cancelled, and its items went back into stock.", "success")
    else:
        flash("Only orders that haven't been started yet can be cancelled.", "error")
    return redirect(url_for("customer.my_orders"))
