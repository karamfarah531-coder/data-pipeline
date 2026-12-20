# Retail Data Pipeline (ETL → Star Schema)

![Tests](https://github.com/karamfarah531-coder/data-pipeline/actions/workflows/tests.yml/badge.svg)

An end-to-end data engineering project: raw files from three source systems are extracted, validated, cleaned and loaded into a **SQLite data warehouse** modeled as a **star schema**, with a reporting mart on top.

```
 data/raw/                          pipeline/                          data/warehouse.db
 ┌──────────────────┐   extract   ┌─────────────┐   load    ┌────────────────────────────────┐
 │ products.json    │ ──────────▶ │  validate   │ ────────▶ │ dim_customer   dim_product     │
 │ customers.csv    │             │  clean      │           │ dim_date       fact_sales      │
 │ orders_<day>.csv │             │  model      │           │ rejected_orders etl_file_log   │
 └──────────────────┘             └─────────────┘           │ mart_daily_sales (reporting)   │
                                                             └────────────────────────────────┘
```

## What it shows

- **Multiple source formats**: JSON (API export), CSV (CRM export), daily CSV drops (shop system).
- **Data quality checks**: every order is checked for missing or unknown customers, unknown products, invalid quantities, bad timestamps and duplicates. Bad rows are **quarantined** in `rejected_orders` with a reason instead of being silently dropped.
- **Incremental & idempotent loads**: each file is logged in `etl_file_log`. Re-running the pipeline skips files already loaded, so nothing is duplicated.
- **Transactions**: each file loads in one transaction, so a failure never leaves half a file in the warehouse.
- **Dimensional modeling**: fact and dimension tables with foreign keys, plus a date dimension.
- **Reporting mart**: `mart_daily_sales` (orders, units and revenue by day and category), ready for Power BI or Tableau.
- **Logging and tests**: an end-to-end test checks idempotency, referential integrity and that the mart matches the fact table.

## Example run

```
INFO    Dimensions loaded: 400 customers, 8 products
INFO    orders_2025-11-01.csv: 45 loaded, 3 rejected
...
INFO    Done. New files: 30, skipped: 0, rows loaded: 1753, rows rejected: 90
INFO      rejected because unknown_product    30
INFO      rejected because missing_customer   30
INFO      rejected because invalid_qty        30
```

Running it again:

```
INFO    Done. New files: 0, skipped: 30, rows loaded: 0, rows rejected: 0
```

## How to run

```bash
pip install -r requirements.txt
python generate_raw.py         # simulate 30 days of raw source files
python run_pipeline.py         # run the ETL (safe to re-run)
python run_pipeline.py --full-refresh
pytest                         # run the tests
```

Query the warehouse:

```sql
SELECT category, SUM(revenue) AS revenue
FROM mart_daily_sales
GROUP BY category
ORDER BY revenue DESC;
```

## Project structure

```
generate_raw.py        simulates source systems
run_pipeline.py        orchestration and logging
pipeline/extract.py    readers for each source
pipeline/transform.py  cleaning, validation, modeling
pipeline/load.py       schema, upserts, transactions, marts
tests/                 unit and end-to-end tests
```

## Tools

Python · pandas · SQLite · SQL · pytest
