"""Extract: read raw source files into DataFrames."""
import json
from pathlib import Path

import pandas as pd


def read_products(raw: Path) -> pd.DataFrame:
    return pd.DataFrame(json.loads((raw / "products.json").read_text())["items"])


def read_customers(raw: Path) -> pd.DataFrame:
    return pd.read_csv(raw / "customers.csv", dtype=str, keep_default_na=False)


def list_order_files(raw: Path) -> list[Path]:
    return sorted(raw.glob("orders_*.csv"))


def read_orders(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    df["source_file"] = path.name
    return df
