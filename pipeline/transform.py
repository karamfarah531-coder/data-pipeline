"""Transform: clean, validate and reshape data for the warehouse."""
import pandas as pd


def clean_customers(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame({
        "customer_id": df["CustomerID"].str.strip(),
        "name": df["Name"].str.strip(),
        "city": df["City"].str.strip().str.title(),
        "email": df["Email"].str.strip().str.lower().replace("", None),
    })
    return out.drop_duplicates("customer_id")


def clean_products(df: pd.DataFrame) -> pd.DataFrame:
    out = df.rename(columns={"sku": "product_id"})
    out["price"] = out["price"].astype(float)
    return out[["product_id", "name", "category", "price"]]


def validate_orders(df: pd.DataFrame, valid_customers: set, valid_products: set):
    """Split orders into (good, rejected). Rejected rows carry a reason column."""
    df = df.drop_duplicates(subset=["order_id"]).copy()
    df["qty"] = pd.to_numeric(df["qty"], errors="coerce")
    df["order_ts"] = pd.to_datetime(df["order_ts"], errors="coerce")

    reasons = pd.Series("", index=df.index)
    checks = {
        "missing_customer": df["customer_id"].eq(""),
        "unknown_customer": ~df["customer_id"].isin(valid_customers) & df["customer_id"].ne(""),
        "unknown_product": ~df["sku"].isin(valid_products),
        "invalid_qty": df["qty"].isna() | (df["qty"] <= 0),
        "bad_timestamp": df["order_ts"].isna(),
    }
    for name, mask in checks.items():
        reasons[mask] = reasons[mask] + name + ";"

    rejected = df[reasons != ""].assign(reason=reasons[reasons != ""].str.rstrip(";"))
    good = df[reasons == ""].copy()
    good["qty"] = good["qty"].astype(int)
    good["order_id"] = good["order_id"].astype(int)
    return good, rejected


def build_fact_sales(orders: pd.DataFrame, products: pd.DataFrame) -> pd.DataFrame:
    f = orders.merge(products[["product_id", "price"]], left_on="sku", right_on="product_id")
    return pd.DataFrame({
        "order_id": f["order_id"],
        "date_key": f["order_ts"].dt.strftime("%Y%m%d").astype(int),
        "order_ts": f["order_ts"].dt.strftime("%Y-%m-%d %H:%M:%S"),
        "customer_id": f["customer_id"],
        "product_id": f["product_id"],
        "qty": f["qty"],
        "unit_price": f["price"],
        "revenue": (f["qty"] * f["price"]).round(2),
        "source_file": f["source_file"],
    })


def build_dim_date(start: str, end: str) -> pd.DataFrame:
    d = pd.date_range(start, end, freq="D")
    return pd.DataFrame({
        "date_key": d.strftime("%Y%m%d").astype(int),
        "date": d.strftime("%Y-%m-%d"),
        "year": d.year, "month": d.month, "day": d.day,
        "weekday": d.day_name(), "is_weekend": d.dayofweek >= 5,
    })
