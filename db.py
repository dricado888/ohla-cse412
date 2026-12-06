"""
Database helpers for the Ohla app.

Every query goes through query() / one() / transaction(), and all of them use
psycopg2 parameters (%s / %(name)s). No SQL is ever built from user input.
"""
import os
from contextlib import contextmanager

import psycopg2
import psycopg2.extras
from psycopg2 import errors
from dotenv import load_dotenv

load_dotenv()


def connect(dbname=None):
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=dbname or os.getenv("DB_NAME", "ohla"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", ""),
        cursor_factory=psycopg2.extras.RealDictCursor,  # rows come back as dicts
    )


def query(sql, params=None):
    """Run a SELECT and return all rows as a list of dicts."""
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()
    finally:
        conn.close()


def one(sql, params=None):
    rows = query(sql, params)
    return rows[0] if rows else None


@contextmanager
def transaction():
    """
    Gives a cursor. Everything run on it is committed together at the end,
    or rolled back together if anything fails (the error is re-raised).
    """
    conn = connect()
    try:
        with conn.cursor() as cur:
            yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def run(sql, params=None):
    """Run a single INSERT / UPDATE / DELETE in its own transaction.
    Returns the number of rows changed."""
    with transaction() as cur:
        cur.execute(sql, params)
        return cur.rowcount


# ---------------------------------------------------------------------------
# Turning database errors into messages a person can read
# ---------------------------------------------------------------------------

# constraint name -> message. Names are the ones PostgreSQL gave our
# Phase 2 constraints (table_column_check, table_column_key, ...).
CONSTRAINT_MESSAGES = {
    "users_email_key": "That email is already used by another account.",
    "listing_pkey": "That item is already listed at this location. Edit the existing listing instead.",
    "listing_quantity_check": "Stock can't be negative.",
    "listing_price_check": "Price can't be negative.",
    "product_variant_pkey": "This product already has a variant with that name.",
    "product_variant_base_price_check": "Price can't be negative.",
    "order_item_quantity_check": "Quantity has to be more than 0.",
    "market_check": "A market's end date can't be before its start date.",
    "market_check1": "A market has to close after it opens.",
    "payment_amount_check": "A payment has to be more than $0.",
    "listing_product_id_vendor_id_fkey": "A vendor can only list its own products.",
}


def friendly_error(e):
    """Return a short, readable message for a database error."""
    diag = getattr(e, "diag", None)
    constraint = diag.constraint_name if diag else None

    if constraint in CONSTRAINT_MESSAGES:
        return CONSTRAINT_MESSAGES[constraint]

    if isinstance(e, errors.RaiseException):
        # our own triggers: their message is already written for people
        return diag.message_primary

    if isinstance(e, errors.ForeignKeyViolation):
        if diag and diag.table_name == "order_item":
            return ("This listing has past orders, so it can't be deleted "
                    "(order history has to stay). Set its stock to 0 or hide it instead.")
        return "That would break a link to other records, so the database refused it."

    if isinstance(e, errors.UniqueViolation):
        return "That already exists."
    if isinstance(e, errors.CheckViolation):
        return f"That value isn't allowed ({constraint})."
    if isinstance(e, errors.NotNullViolation):
        return f"Please fill in {diag.column_name.replace('_', ' ')}."
    if isinstance(e, (errors.InvalidDatetimeFormat, errors.InvalidTextRepresentation,
                      errors.DatetimeFieldOverflow, errors.NumericValueOutOfRange)):
        return "One of the values isn't in the right format."
    return diag.message_primary if diag and diag.message_primary else str(e)
