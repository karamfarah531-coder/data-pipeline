import sqlite3
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import generate_raw  # noqa: E402
import run_pipeline  # noqa: E402
from pipeline import transform  # noqa: E402


def test_validate_orders_rejects_bad_rows():
    df = pd.DataFrame({
        "order_id": ["1", "2", "3", "4", "4"],
        "order_ts": ["2025-11-01 10:00"] * 5,
        "customer_id": ["C1", "", "C1", "C1", "C1"],
        "sku": ["P1", "P1", "P9", "P1", "P1"],
        "qty": ["2", "1", "1", "-1", "-1"],
        "source_file": ["f.csv"] * 5,
    })
    good, rejected = transform.validate_orders(df, {"C1"}, {"P1"})
    assert list(good["order_id"]) == [1]
    assert set(rejected["reason"]) == {"missing_customer", "unknown_product", "invalid_qty"}


def test_end_to_end_is_idempotent(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    monkeypatch.setattr(generate_raw, "RAW", raw)
    generate_raw.main(days=3)
    db = tmp_path / "wh.db"

    first = run_pipeline.run(raw, db)
    second = run_pipeline.run(raw, db)   # re-run must not duplicate anything
    assert first["files"] == 3 and second["files"] == 0 and second["skipped"] == 3

    con = sqlite3.connect(db)
    facts = con.execute("SELECT COUNT(*) FROM fact_sales").fetchone()[0]
    assert facts == first["loaded"]
    orphans = con.execute("""SELECT COUNT(*) FROM fact_sales f
                             LEFT JOIN dim_product p USING (product_id) WHERE p.product_id IS NULL""").fetchone()[0]
    assert orphans == 0
    mart_rev = con.execute("SELECT ROUND(SUM(revenue), 2) FROM mart_daily_sales").fetchone()[0]
    fact_rev = con.execute("SELECT ROUND(SUM(revenue), 2) FROM fact_sales").fetchone()[0]
    assert mart_rev == fact_rev
