"""
Generate a realistic (and intentionally messy) e-commerce dataset.

Why synthetic? It lets anyone reproduce the project end-to-end without
licensing issues, while still containing the real-world problems an analyst
must handle: duplicates, inconsistent labels, missing values, bad dates,
negative quantities and outliers.

Output: data/raw/{customers,products,orders,order_items}.csv
"""
from pathlib import Path
import numpy as np
import pandas as pd

RNG = np.random.default_rng(42)
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

START, END = pd.Timestamp("2023-01-01"), pd.Timestamp("2024-12-31")
N_CUSTOMERS = 6000

REGIONS = {
    "North": ["Chicago", "Detroit", "Minneapolis"],
    "South": ["Houston", "Atlanta", "Miami"],
    "East": ["New York", "Boston", "Philadelphia"],
    "West": ["Los Angeles", "Seattle", "San Francisco"],
}
CHANNELS = ["Organic Search", "Paid Ads", "Social Media", "Email", "Referral"]
CHANNEL_P = [0.30, 0.25, 0.20, 0.15, 0.10]
# Repeat-purchase propensity by acquisition channel (drives retention story)
CHANNEL_LOYALTY = {"Organic Search": 1.0, "Paid Ads": 0.65, "Social Media": 0.75,
                   "Email": 1.35, "Referral": 1.5}

CATEGORIES = {
    # category: (price range, gross margin, return rate)
    "Electronics":   ((80, 900), 0.18, 0.09),
    "Home & Kitchen": ((15, 250), 0.35, 0.05),
    "Fashion":       ((10, 150), 0.50, 0.14),
    "Beauty":        ((5, 80),   0.55, 0.04),
    "Sports":        ((15, 300), 0.32, 0.06),
    "Books":         ((5, 40),   0.28, 0.02),
}


def make_products():
    rows, pid = [], 1000
    for cat, ((lo, hi), margin, _) in CATEGORIES.items():
        for _ in range(RNG.integers(25, 40)):
            price = round(float(np.exp(RNG.uniform(np.log(lo), np.log(hi)))), 2)
            cost = round(price * (1 - margin * RNG.uniform(0.8, 1.2)), 2)
            rows.append({"product_id": f"P{pid}", "product_name": f"{cat.split()[0]} Item {pid}",
                         "category": cat, "unit_price": price, "unit_cost": cost})
            pid += 1
    return pd.DataFrame(rows)


def make_customers():
    region = RNG.choice(list(REGIONS), N_CUSTOMERS, p=[0.22, 0.26, 0.30, 0.22])
    city = [RNG.choice(REGIONS[r]) for r in region]
    # Signups skew later (business is growing)
    span = (END - START).days
    signup = START + pd.to_timedelta((RNG.beta(1.3, 1.0, N_CUSTOMERS) * span).astype(int), "D")
    df = pd.DataFrame({
        "customer_id": [f"C{10000 + i}" for i in range(N_CUSTOMERS)],
        "signup_date": signup,
        "city": city,
        "region": region,
        "acquisition_channel": RNG.choice(CHANNELS, N_CUSTOMERS, p=CHANNEL_P),
        "age": RNG.normal(36, 11, N_CUSTOMERS).clip(18, 75).round().astype(int),
        "gender": RNG.choice(["F", "M", "Other"], N_CUSTOMERS, p=[0.52, 0.45, 0.03]),
    })
    return df


def seasonality(d: pd.Timestamp) -> float:
    m = {11: 1.6, 12: 1.9, 1: 0.8, 2: 0.85, 7: 1.15}.get(d.month, 1.0)
    return m * (1.25 if d.dayofweek >= 5 else 1.0)


def make_orders(customers, products):
    orders, items, oid = [], [], 500000
    prod_by_cat = {c: g for c, g in products.groupby("category")}
    cat_names = list(CATEGORIES)
    cat_p = np.array([0.20, 0.22, 0.24, 0.14, 0.12, 0.08])

    for c in customers.itertuples(index=False):
        loyalty = CHANNEL_LOYALTY[c.acquisition_channel]
        n_orders = 1 + RNG.poisson(1.6 * loyalty)
        d = c.signup_date + pd.Timedelta(days=int(RNG.integers(0, 10)))
        for _ in range(n_orders):
            if d > END:
                break
            # seasonal demand: holiday/weekend dates get extra gift orders
            payment = RNG.choice(["Card", "PayPal", "COD", "Wallet"], p=[0.55, 0.2, 0.1, 0.15])
            cancel_p = 0.12 if payment == "COD" else 0.04   # cash-on-delivery gets refused more
            status = RNG.choice(["Delivered", "Cancelled"], p=[1 - cancel_p, cancel_p])
            discount = RNG.choice([0, 0.05, 0.10, 0.20], p=[0.55, 0.2, 0.17, 0.08])
            if d.month in (11, 12):
                discount = max(discount, RNG.choice([0.10, 0.20], p=[0.6, 0.4]))
            orders.append({"order_id": oid, "customer_id": c.customer_id, "order_date": d,
                           "status": status, "discount_pct": discount,
                           "payment_method": payment})
            for _ in range(RNG.integers(1, 4)):
                cat = RNG.choice(cat_names, p=cat_p)
                p = prod_by_cat[cat].sample(1, random_state=int(RNG.integers(1e9))).iloc[0]
                returned = status == "Delivered" and RNG.random() < CATEGORIES[cat][2]
                items.append({"order_id": oid, "product_id": p.product_id,
                              "quantity": int(RNG.choice([1, 1, 1, 2, 2, 3])),
                              "unit_price": p.unit_price, "returned": returned})
            oid += 1
            if RNG.random() < (seasonality(d) - 1) * 0.5:
                d = d + pd.Timedelta(days=int(RNG.integers(2, 12)))
                continue  # stay near this date -> extra order in peak periods
            # gap until next order (loyal channels come back sooner)
            gap = int(RNG.exponential(95 / loyalty)) + 5
            d = d + pd.Timedelta(days=gap)
            if d.month in (10,) and RNG.random() < 0.4:
                d = d + pd.Timedelta(days=int(RNG.integers(15, 45)))  # pull into Nov/Dec
    return pd.DataFrame(orders), pd.DataFrame(items)


def add_mess(customers, products, orders, items):
    """Inject realistic data-quality issues for the cleaning step."""
    customers = customers.copy()
    idx = RNG.choice(customers.index, 180, replace=False)
    customers.loc[idx, "city"] = customers.loc[idx, "city"].str.upper() + "  "
    customers.loc[RNG.choice(customers.index, 90, replace=False), "age"] = np.nan
    customers.loc[RNG.choice(customers.index, 60, replace=False), "acquisition_channel"] = None
    customers = pd.concat([customers, customers.sample(45, random_state=1)])  # dup customers

    products = products.copy()
    idx = RNG.choice(products.index, 15, replace=False)
    products.loc[idx, "category"] = products.loc[idx, "category"].str.lower()

    orders = orders.copy()
    orders["order_date"] = orders["order_date"].dt.strftime("%Y-%m-%d")
    idx = RNG.choice(orders.index, 300, replace=False)
    orders.loc[idx, "order_date"] = pd.to_datetime(orders.loc[idx, "order_date"]).dt.strftime("%d/%m/%Y")
    orders.loc[RNG.choice(orders.index, 25, replace=False), "order_date"] = None
    orders["status"] = orders["status"].where(RNG.random(len(orders)) > 0.03,
                                              orders["status"].str.lower())
    orders = pd.concat([orders, orders.sample(120, random_state=2)])  # dup orders

    items = items.copy()
    items.loc[RNG.choice(items.index, 40, replace=False), "quantity"] = -1
    items.loc[RNG.choice(items.index, 8, replace=False), "quantity"] = 250  # outliers / typos
    return customers, products, orders, items


if __name__ == "__main__":
    products = make_products()
    customers = make_customers()
    orders, items = make_orders(customers, products)
    customers, products, orders, items = add_mess(customers, products, orders, items)
    for name, df in [("customers", customers), ("products", products),
                     ("orders", orders), ("order_items", items)]:
        df.to_csv(RAW / f"{name}.csv", index=False)
        print(f"{name:12s} {len(df):>7,} rows -> data/raw/{name}.csv")
