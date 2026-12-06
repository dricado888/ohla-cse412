"""Admin pages: overview (vendor leaderboard + table counts) and markets."""
from pathlib import Path

import psycopg2
from flask import Blueprint, flash, redirect, render_template, request, url_for

import db
import helpers as h

bp = Blueprint("admin", __name__, url_prefix="/admin")

VERIFY_SQL = (Path(__file__).parent / "db" / "04_verify.sql").read_text(encoding="utf-8")


@bp.route("/")
@h.login_required("admin")
def overview():
    leaderboard = db.query("""
        SELECT v.vendor_id, v.business_name, v.vendor_type,
               COUNT(DISTINCT vo.order_id) AS orders,
               COALESCE(SUM(oi.quantity), 0) AS units,
               COALESCE(SUM(oi.quantity * oi.unit_price_paid), 0) AS revenue
        FROM vendor v
        LEFT JOIN vendor_order vo ON vo.vendor_id = v.vendor_id AND vo.status <> 'cancelled'
        LEFT JOIN order_item oi   ON oi.order_id = vo.order_id
        GROUP BY v.vendor_id ORDER BY revenue DESC""")
    counts = db.query(VERIFY_SQL)
    return render_template("admin/overview.html", leaderboard=leaderboard, counts=counts)


@bp.route("/markets")
@h.login_required("admin")
def markets():
    rows = db.query("""
        SELECT m.*, COUNT(sl.location_name) AS stops,
               string_agg(v.business_name, ', ' ORDER BY v.business_name) AS vendors
        FROM market m
        LEFT JOIN selling_location sl ON sl.market_id = m.market_id
        LEFT JOIN vendor v ON v.vendor_id = sl.vendor_id
        GROUP BY m.market_id ORDER BY m.start_date""")
    unlinked = db.query("""
        SELECT sl.location_name, sl.address, v.business_name
        FROM selling_location sl JOIN vendor v ON v.vendor_id = sl.vendor_id
        WHERE sl.market_id IS NULL ORDER BY v.business_name""")
    return render_template("admin/markets.html", markets=rows, unlinked=unlinked)


@bp.route("/markets/add", methods=["POST"])
@h.login_required("admin")
def market_add():
    f = request.form
    try:
        db.run("""
            INSERT INTO market (name, market_type, address, start_date, end_date, open_time, close_time)
            VALUES (%s, %s, %s, %s, %s, %s, %s)""",
               (f.get("name", "").strip() or None, f.get("market_type"), f.get("address", "").strip() or None,
                f.get("start_date") or None, f.get("end_date") or None,
                f.get("open_time") or None, f.get("close_time") or None))
    except psycopg2.Error as e:
        flash("Market not added. " + db.friendly_error(e), "error")
        return redirect(url_for("admin.markets"))
    flash(f"Added {f.get('name')}.", "success")
    return redirect(url_for("admin.markets"))


@bp.route("/markets/<int:market_id>/delete", methods=["POST"])
@h.login_required("admin")
def market_delete(market_id):
    """DELETE a market. Vendors' locations there stay, with market_id set to NULL."""
    try:
        with db.transaction() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM selling_location WHERE market_id = %s", (market_id,))
            kept = cur.fetchone()["n"]
            cur.execute("DELETE FROM market WHERE market_id = %s RETURNING name", (market_id,))
            row = cur.fetchone()
    except psycopg2.Error as e:
        flash(db.friendly_error(e), "error")
        return redirect(url_for("admin.markets"))
    if row:
        flash(f"Deleted {row['name']}. Its {kept} vendor location(s) were kept "
              f"and are now listed as not at a market.", "success")
    return redirect(url_for("admin.markets"))
