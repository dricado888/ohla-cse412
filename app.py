"""
Ohla: CSE 412 Phase 3 (Group 25)
Flask web app on the Phase 2 PostgreSQL database.

    python app.py        then open http://127.0.0.1:5000

Sign-in is a demo picker: choose any user from the users table. What you can
do depends on which ISA tables that user is in (customer, vendor_user, admin).
"""
import os

import psycopg2
from flask import Flask, flash, redirect, render_template, request, session, url_for

import db
import helpers as h
from admin import bp as admin_bp
from customer import bp as customer_bp
from vendor import bp as vendor_bp

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-only-secret")

app.register_blueprint(customer_bp)
app.register_blueprint(vendor_bp)
app.register_blueprint(admin_bp)

# template helpers
app.jinja_env.filters["money"] = h.money
app.jinja_env.filters["qty"] = h.qty
app.jinja_env.filters["t12"] = h.t12
app.jinja_env.filters["t12s"] = h.t12s
app.jinja_env.filters["dt"] = h.dt
app.jinja_env.globals.update(
    stock_label=h.stock_label, DAYS=h.DAYS, VENDOR_TYPES=h.VENDOR_TYPES,
    MARKET_TYPES=h.MARKET_TYPES, PAYMENT_METHODS=h.PAYMENT_METHODS,
    NEXT_LABEL=h.NEXT_LABEL, weekly_hours=h.weekly_hours, market_hours=h.market_hours,
)


@app.errorhandler(psycopg2.OperationalError)
def db_down(e):
    return render_template("db_down.html", error=str(e).strip()), 503


# ---------------------------------------------------------------------------
# Sign in / sign up / switching views
# ---------------------------------------------------------------------------

def load_user(user_id):
    """The user plus which roles (ISA subclasses) they have and where they work."""
    user = db.one("""
        SELECT u.user_id, u.name, u.email,
               c.user_id IS NOT NULL  AS is_customer,
               vu.user_id IS NOT NULL AS is_vendor,
               a.user_id IS NOT NULL  AS is_admin
        FROM users u
        LEFT JOIN customer    c  ON c.user_id  = u.user_id
        LEFT JOIN vendor_user vu ON vu.user_id = u.user_id
        LEFT JOIN admin       a  ON a.user_id  = u.user_id
        WHERE u.user_id = %s""", (user_id,))
    if user:
        user["vendors"] = db.query("""
            SELECT v.vendor_id, v.business_name, w.role
            FROM works_for w JOIN vendor v ON v.vendor_id = w.vendor_id
            WHERE w.user_id = %s ORDER BY v.vendor_id""", (user_id,))
    return user


def sign_in(user):
    session.clear()
    session["user_id"] = user["user_id"]
    session["name"] = user["name"]
    session["roles"] = [r for r, ok in (("customer", user["is_customer"]),
                                         ("vendor", user["is_vendor"]),
                                         ("admin", user["is_admin"])) if ok]
    session["vendors"] = [dict(v) for v in user["vendors"]]
    session["mode"] = session["roles"][0] if session["roles"] else None
    if user["vendors"]:
        session["vendor_id"] = user["vendors"][0]["vendor_id"]
        session["vendor_name"] = user["vendors"][0]["business_name"]
    session["cart"] = {}


@app.route("/")
def home():
    if "user_id" not in session:
        return redirect(url_for("login"))
    return redirect({
        "customer": url_for("customer.discover"),
        "vendor": url_for("vendor.dashboard"),
        "admin": url_for("admin.overview"),
    }.get(session.get("mode"), url_for("login")))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = load_user(request.form.get("user_id"))
        if not user:
            flash("That user doesn't exist.", "error")
            return redirect(url_for("login"))
        sign_in(user)
        flash(f"Signed in as {user['name']}.", "success")
        return redirect(url_for("home"))

    users = db.query("""
        SELECT u.user_id, u.name, u.email,
               c.user_id IS NOT NULL  AS is_customer,
               vu.user_id IS NOT NULL AS is_vendor,
               a.user_id IS NOT NULL  AS is_admin,
               string_agg(v.business_name || ' (' || w.role || ')', ', '
                          ORDER BY v.vendor_id) AS works_at
        FROM users u
        LEFT JOIN customer    c  ON c.user_id  = u.user_id
        LEFT JOIN vendor_user vu ON vu.user_id = u.user_id
        LEFT JOIN admin       a  ON a.user_id  = u.user_id
        LEFT JOIN works_for   w  ON w.user_id  = u.user_id
        LEFT JOIN vendor      v  ON v.vendor_id = w.vendor_id
        GROUP BY u.user_id, c.user_id, vu.user_id, a.user_id
        ORDER BY u.user_id""")
    return render_template("login.html", users=users)


@app.route("/signup", methods=["POST"])
def signup():
    """INSERT a new user and make them a customer (one transaction)."""
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    phone = request.form.get("phone", "").strip() or None
    if not name or not email:
        flash("Name and email are required.", "error")
        return redirect(url_for("login"))
    try:
        with db.transaction() as cur:
            cur.execute("INSERT INTO users (name, email, phone) VALUES (%s, %s, %s) "
                        "RETURNING user_id", (name, email, phone))
            user_id = cur.fetchone()["user_id"]
            cur.execute("INSERT INTO customer (user_id) VALUES (%s)", (user_id,))
    except psycopg2.Error as e:
        flash(db.friendly_error(e), "error")
        return redirect(url_for("login"))
    sign_in(load_user(user_id))
    flash(f"Account created. You're signed in as {name} (customer #{user_id}).", "success")
    return redirect(url_for("home"))


@app.route("/mode/<mode>", methods=["POST"])
def switch_mode(mode):
    if mode in session.get("roles", []):
        session["mode"] = mode
    return redirect(url_for("home"))


@app.route("/switch-vendor", methods=["POST"])
def switch_vendor():
    vendor_id = int(request.form.get("vendor_id", 0))
    for v in session.get("vendors", []):
        if v["vendor_id"] == vendor_id:
            session["vendor_id"] = vendor_id
            session["vendor_name"] = v["business_name"]
    return redirect(request.referrer or url_for("vendor.dashboard"))


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=True)
