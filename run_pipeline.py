"""Run the ETL pipeline: raw files -> validated, modeled SQLite warehouse.

Usage:
    python generate_raw.py      # simulate source data
    python run_pipeline.py      # run (safe to re-run: already-loaded files are skipped)
    python run_pipeline.py --full-refresh
"""
import argparse
import logging
from pathlib import Path

from pipeline import extract, load, transform

HERE = Path(__file__).parent
RAW = HERE / "data" / "raw"
WAREHOUSE = HERE / "data" / "warehouse.db"

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s",
                    datefmt="%H:%M:%S")
log = logging.getLogger("etl")


def run(raw: Path = RAW, db: Path = WAREHOUSE, full_refresh: bool = False) -> dict:
    if full_refresh and Path(db).exists():
        Path(db).unlink()
        log.info("Full refresh: dropped existing warehouse")
    con = load.connect(db)

    # Dimensions (small, reloaded every run)
    customers = transform.clean_customers(extract.read_customers(raw))
    products = transform.clean_products(extract.read_products(raw))
    with con:
        load.upsert(con, "dim_customer", customers)
        load.upsert(con, "dim_product", products)
        load.upsert(con, "dim_date", transform.build_dim_date("2025-01-01", "2026-12-31"))
    log.info("Dimensions loaded: %d customers, %d products", len(customers), len(products))

    # Facts (incremental, one file at a time)
    done = load.already_loaded(con)
    stats = {"files": 0, "skipped": 0, "loaded": 0, "rejected": 0}
    for path in extract.list_order_files(raw):
        if path.name in done:
            stats["skipped"] += 1
            continue
        good, rejected = transform.validate_orders(
            extract.read_orders(path), set(customers.customer_id), set(products.product_id))
        fact = transform.build_fact_sales(good, products)
        load.load_batch(con, path.name, fact, rejected)
        stats["files"] += 1
        stats["loaded"] += len(fact)
        stats["rejected"] += len(rejected)
        log.info("%s: %d loaded, %d rejected", path.name, len(fact), len(rejected))

    load.refresh_marts(con)
    log.info("Done. New files: %(files)d, skipped: %(skipped)d, rows loaded: %(loaded)d, "
             "rows rejected: %(rejected)d", stats)

    reasons = con.execute("SELECT reason, COUNT(*) FROM rejected_orders GROUP BY reason "
                          "ORDER BY 2 DESC").fetchall()
    for reason, n in reasons:
        log.info("  rejected because %-18s %d", reason, n)
    con.close()
    return stats


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--full-refresh", action="store_true")
    run(full_refresh=p.parse_args().full_refresh)
