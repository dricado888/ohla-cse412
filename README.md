# Ohla: Local Vendor Marketplace (CSE 412 Phase 3, Group 25)

Ohla helps people in Los Angeles find independent street vendors (food trucks,
carts, flea market and farmers market stalls), see what's in stock, and order
ahead for pickup. Vendors get a simple dashboard for their listings, orders and
sales.

This is a Flask web app on top of our Phase 2 PostgreSQL database (16 tables).
All data is made up (synthetic).

## What you need

- **PostgreSQL 18** (we used 18 on Windows with pgAdmin 4; 14+ should work for the SQL scripts)
- **Python 3.10+**
- A web browser

## Setup (Windows, about 5 minutes)

1. **Get the code**

   ```
   git clone https://github.com/dricado888/ohla-cse412.git
   cd ohla-cse412
   ```

2. **Install the Python packages**

   ```
   pip install -r requirements.txt
   ```

3. **Tell the app how to reach PostgreSQL.** Copy `.env.example` to `.env`
   and put your own PostgreSQL password in it:

   ```
   copy .env.example .env
   notepad .env
   ```

   `DB_NAME=ohla` is the database the app uses. The next step creates it for you.
   `.env` is in `.gitignore`, so your password never gets committed.
   `OHLA_CLOCK` is optional: set it to a Los Angeles time like `2026-12-06 10:00` to see which
   vendors are open at that time (handy when demoing at night). Leave it blank for the real time.

4. **Build the database** (creates `ohla`, all 16 tables, the sample data and the Phase 3 triggers):

   ```
   python reset_db.py
   ```

   It ends by printing the row count of every table. You should see:
   users 15, customer 7, vendor_user 8, admin 2, vendor 6, works_for 9, market 4,
   product 11, product_variant 20, selling_location 12, operating_hours 17,
   listing 36, checkout 16, vendor_order 19, order_item 26, payment 17.

   Run it again any time to put the data back to the start (we do this before recording the demo).

5. **Start the app**

   ```
   python app.py
   ```

   Open **http://127.0.0.1:5000**. You'll see the sign-in page.

If the PostgreSQL service isn't running, the app shows a "can't reach the
database" page. Start it from Windows Services, or in an admin PowerShell:
`Start-Service postgresql-x64-18`.

### Building the database by hand instead (pgAdmin)

`reset_db.py` just runs the files in `db/` in order. To do it in pgAdmin, create
a database called `ohla`, open the Query Tool on it and run:

1. `db/01_schema.sql`
2. `db/02_data_part1.sql`
3. import `db/listing.csv` into the `listing` table (right-click listing → Import/Export Data, header on, delimiter `,`)
4. `db/03_data_part2.sql`
5. `db/05_triggers.sql`
6. `db/04_verify.sql` to check the row counts

### Restoring the database dump instead

`db/ohla_dump.sql` is a `pg_dump` of the finished database (tables, data and
triggers). To restore it into a new, empty database with `psql`:

```
createdb -U postgres ohla
psql -U postgres -d ohla -f db/ohla_dump.sql
```

## Signing in (test accounts)

There are no passwords. The sign-in page lists every row of the `users` table, and
what you can do depends on which ISA tables that user is in. Good accounts to try:

| Account | Role | What to try |
|---|---|---|
| Emily Carter | customer | browse, order from two vendors at once, cancel an order |
| Maria Lopez | owner, Tacos El Sol | dashboard, move orders along, edit listings |
| Marcus Reed | staff at two vendors | switch between Seoul Street BBQ and Chai Wala Cart |
| Luis Hernandez | staff and also a customer | switch between the vendor and customer views |
| Olivia Chen | admin | vendor leaderboard, add or delete a market |

You can also sign up as a new customer from the sign-in page.

## Features

**Customers**
- Discover: search everything in stock, with filters for market, category, vendor type, day of the week
  and "open now". Each location says whether it's open now (Los Angeles time) or when it opens next,
  worked out in SQL from `operating_hours` and the market's dates.
  Stock shows the way each listing's visibility says: exact ("30 left"), approximate ("In stock" / "Only a few left") or hidden.
- Vendor pages: each location with its address, weekly hours or market days, open/closed, and its own prices.
- Cart and checkout: one checkout can include several vendors. It's saved as one checkout, one vendor
  order per vendor and location, the order items, and one payment, all in a single transaction.
- My orders: status of every order, what you paid, and cancelling orders the vendor hasn't started.

**Vendors**
- Dashboard: revenue, orders, units sold, best sellers, online vs in person, low stock.
- Orders: move orders from placed → preparing → ready → picked up, or cancel them.
- Listings: change stock, price and visibility per location; add or delete listings.
- Products: add a product with its first variant, add more variants.
- Walk-up sale: record an in-person sale with no customer account.

**Admins**
- Overview: every vendor's orders and revenue, and the row count of every table.
- Markets: add a market, or delete one (the vendors' locations there are kept).

## Database rules the app shows off

- **Prices paid stay frozen.** `order_item.unit_price_paid` is copied from the listing when the order is
  placed, so changing a price later doesn't change old orders or revenue.
- **Phase 3 triggers** (`db/05_triggers.sql`):
  1. an online order must have a customer (walk-up sales have to be in person);
  2. an order can't take more than the listing has in stock, and placing it lowers the stock
     (cancelling puts it back);
  3. payments on a checkout can't add up to more than the checkout total.
- **Constraint errors become readable messages**: negative stock (CHECK), a duplicate email (UNIQUE),
  deleting a listing that has order history (foreign key from `order_item`), a market that ends before it
  starts (CHECK), and so on.
- **Deleting a market keeps its vendors' locations** (`ON DELETE SET NULL`).

## Project layout

```
app.py            Flask app: sign in, sign up, switching views
customer.py       customer pages (discover, vendor page, cart, checkout, my orders)
vendor.py         vendor pages (dashboard, orders, listings, products, walk-up sale)
admin.py          admin pages (overview, markets)
db.py             database connection, transactions, readable error messages
helpers.py        formatting and small shared helpers
reset_db.py       builds or resets the database from db/
smoke_test.py     runs every main flow against the database, then resets it
db/               Phase 2 SQL files, listing.csv, the Phase 3 triggers, and a full dump (ohla_dump.sql)
templates/        HTML pages (Jinja)
static/           CSS, font and logo
```

All queries use psycopg2 parameters (`%s`), never string-built SQL, and every
multi-step write runs inside one transaction.

## Credits

- The logo, the Ohla blue and the awning edge come from our teammate's Ohla app.
- Font: Figtree (SIL Open Font License, see `static/fonts`).
