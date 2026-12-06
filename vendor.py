"""Vendor pages: dashboard (analytics), orders, listings (inventory), products, walk-up sale."""
import psycopg2
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

import db
import helpers as h

bp = Blueprint("vendor", __name__, url_prefix="/vendor")


def vid():
    return session["vendor_id"]


def back(endpoint="vendor.listings"):
    return redirect(request.referrer or url_for(endpoint))


# ---------------------------------------------------------------------------
# Dashboard: analytics. Revenue always uses unit_price_paid, never the
# current listing price, and cancelled orders don't count.
# ---------------------------------------------------------------------------

@bp.route("/")
@h.login_required("vendor")
def dashboard():
    stats = db.one("""
        SELECT COUNT(DISTINCT vo.order_id)                         AS orders,
               COALESCE(SUM(oi.quantity), 0)                       AS units,
               COALESCE(SUM(oi.quantity * oi.unit_price_paid), 0)  AS revenue
        FROM vendor_order vo JOIN order_item oi ON oi.order_id = vo.order_id
        WHERE vo.vendor_id = %s AND vo.status <> 'cancelled'""", (vid(),))
    open_orders = db.one("""
        SELECT COUNT(*) AS n FROM vendor_order
        WHERE vendor_id = %s AND status IN ('placed', 'preparing', 'ready')""", (vid(),))["n"]
    by_product = db.query("""
        SELECT p.name AS product, oi.variant_name,
               SUM(oi.quantity) AS units,
               SUM(oi.quantity * oi.unit_price_paid) AS revenue
        FROM vendor_order vo
        JOIN order_item oi ON oi.order_id = vo.order_id
        JOIN product p     ON p.product_id = oi.product_id
        WHERE vo.vendor_id = %s AND vo.status <> 'cancelled'
        GROUP BY p.name, oi.variant_name ORDER BY revenue DESC""", (vid(),))
    by_channel = db.query("""
        SELECT vo.channel, COUNT(DISTINCT vo.order_id) AS orders,
               SUM(oi.quantity * oi.unit_price_paid) AS revenue
        FROM vendor_order vo JOIN order_item oi ON oi.order_id = vo.order_id
        WHERE vo.vendor_id = %s AND vo.status <> 'cancelled'
        GROUP BY vo.channel ORDER BY vo.channel""", (vid(),))
    low_stock = db.query("""
        SELECT p.name AS product, l.variant_name, l.location_name, l.quantity
        FROM listing l JOIN product p ON p.product_id = l.product_id
        WHERE l.vendor_id = %s AND l.quantity < 10
        ORDER BY l.quantity, p.name""", (vid(),))
    return render_template("vendor/dashboard.html", stats=stats, open_orders=open_orders,
                           by_product=by_product, by_channel=by_channel, low_stock=low_stock)


# ---------------------------------------------------------------------------
# Orders: see incoming orders and move them along
# ---------------------------------------------------------------------------

@bp.route("/orders")
@h.login_required("vendor")
def orders():
    status = request.args.get("status") or None
    rows = db.query("""
        SELECT vo.*, c.created_at, u.name AS customer_name
        FROM vendor_order vo
        JOIN checkout c    ON c.checkout_id = vo.checkout_id
        LEFT JOIN users u  ON u.user_id = c.customer_id
        WHERE vo.vendor_id = %(v)s AND (%(s)s::text IS NULL OR vo.status = %(s)s)
        ORDER BY CASE vo.status WHEN 'placed' THEN 0 WHEN 'preparing' THEN 1
                                WHEN 'ready' THEN 2 ELSE 3 END,
                 c.created_at DESC""", {"v": vid(), "s": status})
    items = db.query("""
        SELECT oi.*, p.name AS product, l.price AS price_now
        FROM order_item oi
        JOIN product p ON p.product_id = oi.product_id
        JOIN listing l ON l.product_id = oi.product_id AND l.variant_name = oi.variant_name
                      AND l.vendor_id = oi.vendor_id AND l.location_name = oi.location_name
        WHERE oi.vendor_id = %s""", (vid(),))
    for o in rows:
        o["items"] = [i for i in items if i["order_id"] == o["order_id"]]
        o["total"] = sum(i["quantity"] * i["unit_price_paid"] for i in o["items"])
    counts = {r["status"]: r["n"] for r in db.query("""
        SELECT status, COUNT(*) AS n FROM vendor_order WHERE vendor_id = %s GROUP BY status""", (vid(),))}
    return render_template("vendor/orders.html", orders=rows, status=status, counts=counts)


@bp.route("/orders/<int:order_id>/status", methods=["POST"])
@h.login_required("vendor")
def order_status(order_id):
    """UPDATE the order status one step forward, or cancel it."""
    current = request.form.get("current")
    new = "cancelled" if request.form.get("action") == "cancel" else h.NEXT_STATUS.get(current)
    if not new or current not in h.NEXT_STATUS:   # picked up and cancelled orders are final
        flash("That order can't move any further.", "error")
        return back("vendor.orders")
    try:
        # "AND status = current" makes sure nobody else changed it in the meantime
        changed = db.run("""
            UPDATE vendor_order SET status = %s
            WHERE order_id = %s AND vendor_id = %s AND status = %s""",
                         (new, order_id, vid(), current))
    except psycopg2.Error as e:
        flash(db.friendly_error(e), "error")
        return back("vendor.orders")
    if changed:
        extra = " Its items went back into stock." if new == "cancelled" else ""
        flash(f"Order #{order_id} is now {new.replace('_', ' ')}.{extra}", "success")
    else:
        flash("That order was already updated. Refresh to see its status.", "error")
    return back("vendor.orders")


# ---------------------------------------------------------------------------
# Listings: price, stock and visibility per variant per location
# ---------------------------------------------------------------------------

@bp.route("/listings")
@h.login_required("vendor")
def listings():
    rows = db.query("""
        SELECT l.*, p.name AS product, pv.unit_of_measure, pv.base_price,
               (SELECT COUNT(*) FROM order_item oi
                 WHERE oi.product_id = l.product_id AND oi.variant_name = l.variant_name
                   AND oi.vendor_id = l.vendor_id AND oi.location_name = l.location_name) AS times_ordered
        FROM listing l
        JOIN product p          ON p.product_id = l.product_id
        JOIN product_variant pv ON pv.product_id = l.product_id AND pv.variant_name = l.variant_name
        WHERE l.vendor_id = %s
        ORDER BY l.location_name, p.name, l.variant_name""", (vid(),))
    locations = db.query("""
        SELECT sl.location_name, sl.address, m.name AS market_name
        FROM selling_location sl LEFT JOIN market m ON m.market_id = sl.market_id
        WHERE sl.vendor_id = %s ORDER BY sl.location_name""", (vid(),))
    variants = db.query("""
        SELECT pv.product_id, pv.variant_name, p.name AS product, pv.base_price, pv.unit_of_measure
        FROM product_variant pv JOIN product p ON p.product_id = pv.product_id
        WHERE p.vendor_id = %s ORDER BY p.name, pv.variant_name""", (vid(),))
    for loc in locations:
        loc["items"] = [r for r in rows if r["location_name"] == loc["location_name"]]
    return render_template("vendor/listings.html", locations=locations, variants=variants)


@bp.route("/listings/add", methods=["POST"])
@h.login_required("vendor")
def listing_add():
    """INSERT a listing. A blank price means 'use the variant's base price'."""
    f = request.form
    product_id, variant = f.get("variant", "|").split("|", 1)
    try:
        with db.transaction() as cur:
            cur.execute("""
                INSERT INTO listing (product_id, variant_name, vendor_id, location_name,
                                     quantity, price, visibility)
                SELECT pv.product_id, pv.variant_name, %(v)s, %(loc)s, %(qty)s,
                       COALESCE(%(price)s, pv.base_price), %(vis)s
                FROM product_variant pv
                WHERE pv.product_id = %(pid)s AND pv.variant_name = %(var)s
                RETURNING price, (SELECT name FROM product p WHERE p.product_id = listing.product_id) AS product""",
                        {"v": vid(), "loc": f.get("location_name"), "qty": f.get("quantity") or 0,
                         "price": f.get("price") or None, "vis": f.get("visibility", "exact"),
                         "pid": product_id, "var": variant})
            row = cur.fetchone()
    except psycopg2.Error as e:
        flash("Listing not added. " + db.friendly_error(e), "error")
        return back()
    flash(f"Now selling {row['product']} ({variant}) at {f.get('location_name')} for {h.money(row['price'])}.",
          "success")
    return back()


@bp.route("/listings/update", methods=["POST"])
@h.login_required("vendor")
def listing_update():
    """UPDATE stock, price and visibility. Past orders keep their unit_price_paid."""
    f = request.form
    try:
        db.run("""
            UPDATE listing SET quantity = %s, price = %s, visibility = %s
            WHERE product_id = %s AND variant_name = %s AND vendor_id = %s AND location_name = %s""",
               (f.get("quantity"), f.get("price"), f.get("visibility"),
                f.get("product_id"), f.get("variant_name"), vid(), f.get("location_name")))
    except psycopg2.Error as e:
        flash("Not saved. " + db.friendly_error(e), "error")
        return back()
    flash(f"Saved {f.get('product_name')} ({f.get('variant_name')}) at {f.get('location_name')}.", "success")
    return back()


@bp.route("/listings/delete", methods=["POST"])
@h.login_required("vendor")
def listing_delete():
    """DELETE a listing. The order_item foreign key blocks it if it was ever ordered."""
    f = request.form
    try:
        db.run("""
            DELETE FROM listing
            WHERE product_id = %s AND variant_name = %s AND vendor_id = %s AND location_name = %s""",
               (f.get("product_id"), f.get("variant_name"), vid(), f.get("location_name")))
    except psycopg2.Error as e:
        flash("Not deleted. " + db.friendly_error(e), "error")
        return back()
    flash(f"Removed {f.get('product_name')} ({f.get('variant_name')}) from {f.get('location_name')}.", "success")
    return back()


# ---------------------------------------------------------------------------
# Products and variants
# ---------------------------------------------------------------------------

@bp.route("/products")
@h.login_required("vendor")
def products():
    prods = db.query("SELECT * FROM product WHERE vendor_id = %s ORDER BY name", (vid(),))
    variants = db.query("""
        SELECT pv.*,
               (SELECT COUNT(*) FROM listing l WHERE l.product_id = pv.product_id
                  AND l.variant_name = pv.variant_name) AS locations
        FROM product_variant pv JOIN product p ON p.product_id = pv.product_id
        WHERE p.vendor_id = %s ORDER BY pv.variant_name""", (vid(),))
    for p in prods:
        p["variants"] = [v for v in variants if v["product_id"] == p["product_id"]]
    return render_template("vendor/products.html", products=prods)


@bp.route("/products/add", methods=["POST"])
@h.login_required("vendor")
def product_add():
    """INSERT a product and its first variant together (one transaction)."""
    f = request.form
    try:
        with db.transaction() as cur:
            cur.execute("""
                INSERT INTO product (vendor_id, name, description, category)
                VALUES (%s, %s, %s, %s) RETURNING product_id""",
                        (vid(), f.get("name", "").strip() or None, f.get("description") or None,
                         f.get("category", "").strip().lower() or None))
            pid = cur.fetchone()["product_id"]
            cur.execute("""
                INSERT INTO product_variant (product_id, variant_name, size, color, unit_of_measure, base_price)
                VALUES (%s, %s, %s, %s, %s, %s)""",
                        (pid, f.get("variant_name", "").strip() or None, f.get("size") or None,
                         f.get("color") or None, f.get("unit_of_measure") or "each",
                         f.get("base_price") or None))
    except psycopg2.Error as e:
        flash("Product not added. " + db.friendly_error(e), "error")
        return back("vendor.products")
    flash(f"Added {f.get('name')} (product #{pid}). List it at a location on the Listings page.", "success")
    return back("vendor.products")


@bp.route("/variants/add", methods=["POST"])
@h.login_required("vendor")
def variant_add():
    f = request.form
    try:
        # the subquery makes sure the product belongs to this vendor
        changed = db.run("""
            INSERT INTO product_variant (product_id, variant_name, size, color, unit_of_measure, base_price)
            SELECT product_id, %s, %s, %s, %s, %s FROM product
            WHERE product_id = %s AND vendor_id = %s""",
                         (f.get("variant_name", "").strip() or None, f.get("size") or None,
                          f.get("color") or None, f.get("unit_of_measure") or "each",
                          f.get("base_price") or None, f.get("product_id"), vid()))
    except psycopg2.Error as e:
        flash("Variant not added. " + db.friendly_error(e), "error")
        return back("vendor.products")
    if changed:
        flash(f"Added the {f.get('variant_name')} variant.", "success")
    return back("vendor.products")


# ---------------------------------------------------------------------------
# Walk-up sale: someone buys at the stall with no account.
# checkout.customer_id is NULL, so the order has to be in_person (trigger 1).
# ---------------------------------------------------------------------------

@bp.route("/walkup", methods=["GET", "POST"])
@h.login_required("vendor")
def walkup():
    locations = db.query("SELECT location_name FROM selling_location WHERE vendor_id = %s "
                         "ORDER BY location_name", (vid(),))
    location = request.values.get("location") or (locations[0]["location_name"] if locations else None)

    if request.method == "POST":
        picked = []
        for key, value in request.form.items():
            if key.startswith("amt|") and value.strip():
                amount = h.to_decimal(value)
                if amount is None or amount <= 0:
                    continue
                _, pid, variant = key.split("|", 2)
                picked.append((pid, variant, amount))
        if not picked:
            flash("Enter an amount for at least one item.", "error")
            return redirect(url_for("vendor.walkup", location=location))
        method = request.form.get("method", "cash")
        try:
            with db.transaction() as cur:
                cur.execute("INSERT INTO checkout (customer_id) VALUES (NULL) RETURNING checkout_id")
                checkout_id = cur.fetchone()["checkout_id"]
                cur.execute("""
                    INSERT INTO vendor_order (checkout_id, vendor_id, location_name, status, channel)
                    VALUES (%s, %s, %s, 'picked_up', 'in_person') RETURNING order_id""",
                            (checkout_id, vid(), location))
                order_id = cur.fetchone()["order_id"]
                for pid, variant, amount in picked:
                    cur.execute("""
                        INSERT INTO order_item (order_id, product_id, variant_name, vendor_id,
                                                location_name, quantity, unit_price_paid)
                        SELECT %s, product_id, variant_name, vendor_id, location_name, %s, price
                        FROM listing WHERE product_id = %s AND variant_name = %s
                                       AND vendor_id = %s AND location_name = %s""",
                                (order_id, amount, pid, variant, vid(), location))
                cur.execute("SELECT SUM(quantity * unit_price_paid) AS t FROM order_item WHERE order_id = %s",
                            (order_id,))
                total = cur.fetchone()["t"]
                cur.execute("""INSERT INTO payment (checkout_id, amount, method, status, paid_at)
                               VALUES (%s, %s, %s, 'completed', now())""", (checkout_id, total, method))
        except psycopg2.Error as e:
            flash("Sale not recorded. " + db.friendly_error(e), "error")
            return redirect(url_for("vendor.walkup", location=location))
        flash(f"Walk-up sale recorded: order #{order_id}, {h.money(total)} paid by "
              f"{h.PAYMENT_METHODS[method].lower()}. Stock was updated.", "success")
        return redirect(url_for("vendor.walkup", location=location))

    items = db.query("""
        SELECT l.*, p.name AS product, pv.unit_of_measure
        FROM listing l
        JOIN product p ON p.product_id = l.product_id
        JOIN product_variant pv ON pv.product_id = l.product_id AND pv.variant_name = l.variant_name
        WHERE l.vendor_id = %s AND l.location_name = %s
        ORDER BY p.name, l.variant_name""", (vid(), location))
    return render_template("vendor/walkup.html", locations=locations, location=location, items=items)
