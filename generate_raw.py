"""Simulate raw source data landing from different systems (data/raw/).

- products.json          : product catalog exported from an API (JSON)
- customers.csv          : CRM export (CSV, with messy values)
- orders_YYYY-MM-DD.csv  : one file per day from the shop system, with some bad rows
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

RAW = Path(__file__).parent / "data" / "raw"


def main(days: int = 30, seed: int = 3) -> None:
    rng = np.random.default_rng(seed)
    RAW.mkdir(parents=True, exist_ok=True)

    products = [
        {"sku": f"P{i:03d}", "name": n, "category": c, "price": p}
        for i, (n, c, p) in enumerate([
            ("Wireless Mouse", "Accessories", 12.5), ("Mechanical Keyboard", "Accessories", 45),
            ("27in Monitor", "Displays", 180), ("Laptop Stand", "Accessories", 22),
            ("USB-C Hub", "Accessories", 18), ("Noise-Cancel Headphones", "Audio", 95),
            ("Webcam HD", "Video", 38), ("Portable SSD 1TB", "Storage", 85),
        ], start=1)
    ]
    (RAW / "products.json").write_text(json.dumps({"items": products}, indent=2))

    n = 400
    cities = np.array(["amman", "Amman ", "IRBID", "Zarqa", "aqaba", "Irbid"])
    pd.DataFrame({
        "CustomerID": [f"C{i:04d}" for i in range(1, n + 1)],
        "Name": [f"Customer {i}" for i in range(1, n + 1)],
        "City": rng.choice(cities, n),
        "Email": [f"user{i}@example.com" if rng.random() > .05 else "" for i in range(1, n + 1)],
    }).to_csv(RAW / "customers.csv", index=False)

    start = pd.Timestamp("2025-11-01")
    oid = 1
    for d in range(days):
        day = start + pd.Timedelta(days=d)
        k = int(rng.integers(40, 90))
        df = pd.DataFrame({
            "order_id": range(oid, oid + k),
            "order_ts": [str(day + pd.Timedelta(minutes=int(m))) for m in rng.integers(0, 1440, k)],
            "customer_id": [f"C{c:04d}" for c in rng.integers(1, n + 1, k)],
            "sku": rng.choice([p["sku"] for p in products], k),
            "qty": rng.integers(1, 4, k).astype(str),
        })
        oid += k
        # Inject realistic problems
        bad = rng.choice(k, 3, replace=False)
        df.loc[bad[0], "qty"] = "-1"            # invalid quantity
        df.loc[bad[1], "sku"] = "P999"          # unknown product
        df.loc[bad[2], "customer_id"] = ""      # missing customer
        df = pd.concat([df, df.sample(2, random_state=d)])  # duplicates
        df.to_csv(RAW / f"orders_{day.date()}.csv", index=False)
    print(f"Wrote products.json, customers.csv and {days} daily order files to {RAW}/")


if __name__ == "__main__":
    main()
