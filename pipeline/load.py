"""Load: write to a SQLite warehouse (star schema) with incremental, idempotent loads."""
import sqlite3
from pathlib import Path

import pandas as pd

SCHEMA = """
CREATE TABLE IF NOT EXISTS dim_customer (customer_id TEXT PRIMARY KEY, name TEXT, city TEXT, email TEXT);
CREATE TABLE IF NOT EXISTS dim_product  (product_id TEXT PRIMARY KEY, name TEXT, category TEXT, price REAL);
CREATE TABLE IF NOT EXISTS dim_date     (date_key INTEGER PRIMARY KEY, date TEXT, year INT, month INT,
                                         day INT, weekday TEXT, is_weekend INT);
CREATE TABLE IF NOT EXISTS fact_sales   (order_id INTEGER PRIMARY KEY, date_key INT, order_ts TEXT,
                                         customer_id TEXT, product_id TEXT, qty INT, unit_price REAL,
                                         revenue REAL, source_file TEXT,
                                         FOREIGN KEY (customer_id) REFERENCES dim_customer(customer_id),
                                         FOREIGN KEY (product_id)  REFERENCES dim_product(product_id),
                                         FOREIGN KEY (date_key)    REFERENCES dim_date(date_key));
CREATE TABLE IF NOT EXISTS rejected_orders (order_id TEXT, source_file TEXT, reason TEXT, raw TEXT);
CREATE TABLE IF NOT EXISTS etl_file_log (file_name TEXT PRIMARY KEY, loaded_at TEXT,
                                         rows_loaded INT, rows_rejected INT);
"""

MART_SQL = """
DROP TABLE IF EXISTS mart_daily_sales;
CREATE TABLE mart_daily_sales AS
SELECT d.date, d.weekday, p.category,
       COUNT(*)            AS orders,
       SUM(f.qty)          AS units,
       ROUND(SUM(f.revenue), 2) AS revenue
FROM fact_sales f
JOIN dim_date d    ON d.date_key = f.date_key
JOIN dim_product p ON p.product_id = f.product_id
GROUP BY d.date, d.weekday, p.category;
"""


def connect(path: Path | str) -> sqlite3.Connection:
    con = sqlite3.connect(path)
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(SCHEMA)
    return con


def upsert(con, table: str, df: pd.DataFrame) -> None:
    cols = ",".join(df.columns)
    marks = ",".join("?" * len(df.columns))
    con.executemany(f"INSERT OR REPLACE INTO {table} ({cols}) VALUES ({marks})",
                    df.astype(object).where(df.notna(), None).itertuples(index=False))


def already_loaded(con) -> set:
    return {r[0] for r in con.execute("SELECT file_name FROM etl_file_log")}


def load_batch(con, file_name: str, fact: pd.DataFrame, rejected: pd.DataFrame) -> None:
    """Load one file in a single transaction, so a failure never leaves half a file loaded."""
    with con:
        upsert(con, "fact_sales", fact)
        if len(rejected):
            con.executemany(
                "INSERT INTO rejected_orders VALUES (?, ?, ?, ?)",
                [(str(r.order_id), r.source_file, r.reason,
                  rejected.drop(columns="reason").loc[i].to_json(default_handler=str))
                 for i, r in rejected.iterrows()],
            )
        con.execute("INSERT INTO etl_file_log VALUES (?, datetime('now'), ?, ?)",
                    (file_name, len(fact), len(rejected)))


def refresh_marts(con) -> None:
    con.executescript(MART_SQL)
