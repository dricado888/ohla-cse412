"""
Builds (or resets) the Ohla database from the SQL files in db/.

    python reset_db.py

1. creates the database named in .env (DB_NAME) if it doesn't exist
2. runs 01_schema.sql (drops and recreates all 16 tables)
3. runs 02_data_part1.sql, imports listing.csv, runs 03_data_part2.sql
4. runs 05_triggers.sql (the Phase 3 triggers)
5. prints the row count of every table (04_verify.sql)

Run it before recording the demo so every flow starts from the same data.
"""
import os
from pathlib import Path

from psycopg2 import sql

import db

DB_DIR = Path(__file__).parent / "db"
DB_NAME = os.getenv("DB_NAME", "ohla")


def create_database_if_missing():
    conn = db.connect("postgres")
    conn.autocommit = True  # CREATE DATABASE can't run inside a transaction
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (DB_NAME,))
        if cur.fetchone() is None:
            cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(DB_NAME)))
            print(f"created database {DB_NAME}")
    conn.close()


def run_file(cur, name):
    print(f"running {name}")
    cur.execute((DB_DIR / name).read_text(encoding="utf-8"))


def main():
    create_database_if_missing()
    with db.transaction() as cur:
        run_file(cur, "01_schema.sql")
        run_file(cur, "02_data_part1.sql")
        print("importing listing.csv")
        with open(DB_DIR / "listing.csv", encoding="utf-8") as f:
            cur.copy_expert("COPY listing FROM STDIN WITH (FORMAT csv, HEADER true)", f)
        run_file(cur, "03_data_part2.sql")
        run_file(cur, "05_triggers.sql")

    print()
    for row in db.query((DB_DIR / "04_verify.sql").read_text(encoding="utf-8")):
        print(f"  {row['table_name']:<17} {row['row_count']}")
    print(f"\nDatabase '{DB_NAME}' is ready.")


if __name__ == "__main__":
    main()
