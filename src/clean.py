"""
Clean the raw CSVs and load them into a SQLite database (data/processed/ecommerce.db).

Every fix is logged to reports/data_quality_log.md so the cleaning is auditable.
"""
from pathlib import Path
import sqlite3
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)
log: list[str] = []


def note(table, issue, n):
    log.append(f"| {table} | {issue} | {n:,} |")


def clean_customers(df):
    n = df.duplicated("customer_id").sum(); note("customers", "Duplicate customer_id rows removed", n)
    df = df.drop_duplicates("customer_id").copy()
    bad = (df["city"] != df["city"].str.strip().str.title()).sum()
    df["city"] = df["city"].str.strip().str.title(); note("customers", "City casing / whitespace standardised", bad)
    n = df["age"].isna().sum()
    df["age"] = df["age"].fillna(df["age"].median()).astype(int); note("customers", "Missing age imputed with median", n)
    n = df["acquisition_channel"].isna().sum()
    df["acquisition_channel"] = df["acquisition_channel"].fillna("Unknown"); note("customers", "Missing channel set to 'Unknown'", n)
    df["signup_date"] = pd.to_datetime(df["signup_date"]).dt.date
    return df


def clean_products(df):
    mapping = {c.lower(): c for c in df["category"].unique() if c != c.lower()}
    bad = df["category"].isin(mapping).sum()
    df["category"] = df["category"].replace(mapping); note("products", "Category casing standardised", bad)
    return df


def clean_orders(df):
    n = df.duplicated().sum(); note("orders", "Exact duplicate orders removed", n)
    df = df.drop_duplicates().copy()
    iso = pd.to_datetime(df["order_date"], format="%Y-%m-%d", errors="coerce")
    dmy = pd.to_datetime(df["order_date"], format="%d/%m/%Y", errors="coerce")
    note("orders", "Dates in DD/MM/YYYY converted to ISO", int((iso.isna() & dmy.notna()).sum()))
    df["order_date"] = iso.fillna(dmy)
    n = df["order_date"].isna().sum(); note("orders", "Orders with missing date dropped", n)
    df = df.dropna(subset=["order_date"])
    df["order_date"] = df["order_date"].dt.date
    n = (df["status"] != df["status"].str.title()).sum()
    df["status"] = df["status"].str.title(); note("orders", "Status casing standardised", n)
    return df


def clean_items(df, valid_orders):
    n = (df["quantity"] <= 0).sum(); note("order_items", "Non-positive quantity rows dropped", n)
    df = df[df["quantity"] > 0]
    n = (df["quantity"] > 20).sum(); note("order_items", "Quantity outliers (>20, likely typos) dropped", n)
    df = df[df["quantity"] <= 20]
    n = (~df["order_id"].isin(valid_orders)).sum(); note("order_items", "Orphan items (order dropped) removed", n)
    df = df[df["order_id"].isin(valid_orders)].copy()
    df["returned"] = df["returned"].astype(int)
    return df


if __name__ == "__main__":
    customers = clean_customers(pd.read_csv(RAW / "customers.csv"))
    products = clean_products(pd.read_csv(RAW / "products.csv"))
    orders = clean_orders(pd.read_csv(RAW / "orders.csv"))
    items = clean_items(pd.read_csv(RAW / "order_items.csv"), set(orders["order_id"]))

    db = OUT / "ecommerce.db"
    db.unlink(missing_ok=True)
    with sqlite3.connect(db) as con:
        for name, df in [("customers", customers), ("products", products),
                         ("orders", orders), ("order_items", items)]:
            df.to_sql(name, con, index=False)
            df.to_csv(OUT / f"{name}_clean.csv", index=False)
        con.executescript((ROOT / "sql" / "01_schema_views.sql").read_text())

    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "data_quality_log.md").write_text(
        "# Data Quality Log\n\nIssues found and fixed by `src/clean.py`.\n\n"
        "| Table | Issue | Rows affected |\n|---|---|---|\n" + "\n".join(log) + "\n")
    print("\n".join(log))
    print(f"\nLoaded -> {db.relative_to(ROOT)}")
