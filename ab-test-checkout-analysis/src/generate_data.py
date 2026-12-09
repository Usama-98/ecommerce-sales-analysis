"""
Generate event-level data for a 28-day A/B test of a redesigned checkout page.

Scenario: an online meal-kit store tested a new one-page checkout ("treatment")
against the current three-step checkout ("control"). Users were randomly split
50/50 when they first visited the site.

Built-in behaviour (what the analysis should discover):
  * The new checkout lifts checkout -> purchase conversion, mostly on mobile.
  * The lift is larger in week 1 (novelty) and settles afterwards.
  * Average order value is slightly lower in treatment (upsell step removed).

Built-in data problems (what the cleaning must catch):
  * ~0.8% of users were exposed to BOTH variants (assignment bug) -> exclude.
  * Duplicate event rows from client retries.
  * Events logged before the user's assignment time.
  * A few test/internal accounts.

Output: data/raw/users.csv, data/raw/events.csv
"""
from pathlib import Path
import numpy as np
import pandas as pd

RNG = np.random.default_rng(7)
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

N_USERS = 92_000
START = pd.Timestamp("2024-09-02")
DAYS = 28

# Funnel step probabilities: product view -> add to cart -> begin checkout -> purchase
P_CART = {"mobile": 0.27, "desktop": 0.34}
P_CHECKOUT = {"mobile": 0.43, "desktop": 0.50}
P_PURCHASE_CONTROL = {"mobile": 0.28, "desktop": 0.38}
LIFT_STEADY = {"mobile": 0.20, "desktop": 0.0}     # relative lift on the purchase step
NOVELTY_EXTRA = 0.15                                  # extra relative lift in week 1, decays
SOURCES = ["Organic", "Paid Search", "Social", "Email", "Direct"]


def make_users():
    day = RNG.integers(0, DAYS, N_USERS)
    secs = RNG.integers(0, 86_400, N_USERS)
    users = pd.DataFrame({
        "user_id": np.arange(1, N_USERS + 1) + 700_000,
        "assigned_at": START + pd.to_timedelta(day, "D") + pd.to_timedelta(secs, "s"),
        "variant": RNG.choice(["control", "treatment"], N_USERS),
        "device": RNG.choice(["mobile", "desktop"], N_USERS, p=[0.62, 0.38]),
        "user_type": RNG.choice(["new", "returning"], N_USERS, p=[0.7, 0.3]),
        "traffic_source": RNG.choice(SOURCES, N_USERS, p=[0.32, 0.24, 0.18, 0.12, 0.14]),
        "country": RNG.choice(["US", "UK", "CA", "AU"], N_USERS, p=[0.6, 0.18, 0.13, 0.09]),
    })
    return users


def make_events(users):
    rows = []
    for u in users.itertuples(index=False):
        t = u.assigned_at
        dev = u.device
        ret_boost = 1.15 if u.user_type == "returning" else 1.0
        rows.append((u.user_id, t, "product_view", u.variant, np.nan))
        if RNG.random() > P_CART[dev] * ret_boost:
            continue
        t += pd.Timedelta(seconds=int(RNG.integers(20, 600)))
        rows.append((u.user_id, t, "add_to_cart", u.variant, np.nan))
        if RNG.random() > P_CHECKOUT[dev]:
            continue
        t += pd.Timedelta(seconds=int(RNG.integers(15, 300)))
        rows.append((u.user_id, t, "begin_checkout", u.variant, np.nan))

        p = P_PURCHASE_CONTROL[dev] * ret_boost
        if u.variant == "treatment":
            days_in = (u.assigned_at - START).days
            novelty = NOVELTY_EXTRA * np.exp(-days_in / 5)
            p *= 1 + LIFT_STEADY[dev] + novelty
        if RNG.random() > p:
            continue
        t += pd.Timedelta(seconds=int(RNG.integers(30, 420)))
        aov = RNG.lognormal(np.log(62), 0.35)
        if u.variant == "treatment":
            aov *= 0.97          # fewer add-ons without the upsell step
        rows.append((u.user_id, t, "purchase", u.variant, round(aov, 2)))
    return pd.DataFrame(rows, columns=["user_id", "event_ts", "event_name", "variant", "revenue"])


def add_mess(users, events):
    # 1) users exposed to both variants: a second product_view under the other variant
    both = users.sample(frac=0.008, random_state=1)
    extra = both.assign(
        event_ts=both.assigned_at + pd.Timedelta(hours=3),
        event_name="product_view",
        variant=np.where(both.variant == "control", "treatment", "control"),
        revenue=np.nan)[["user_id", "event_ts", "event_name", "variant", "revenue"]]
    events = pd.concat([events, extra])

    # 2) duplicate events from client retries
    events = pd.concat([events, events.sample(1_500, random_state=2)])

    # 3) events logged before assignment (clock skew)
    idx = events.sample(60, random_state=3).index.unique()
    events.loc[idx, "event_ts"] = events.loc[idx, "event_ts"] - pd.Timedelta(days=2)

    # 4) internal test accounts that clicked through everything
    test_ids = np.arange(1, 26) + 999_000
    test_users = pd.DataFrame({
        "user_id": test_ids, "assigned_at": START, "variant": "treatment",
        "device": "desktop", "user_type": "returning", "traffic_source": "Direct",
        "country": "US"})
    users = pd.concat([users, test_users])
    test_events = pd.DataFrame([(i, START + pd.Timedelta(minutes=k), e, "treatment",
                                 1.0 if e == "purchase" else np.nan)
                                for i in test_ids
                                for k, e in enumerate(["product_view", "add_to_cart",
                                                       "begin_checkout", "purchase"])],
                               columns=events.columns)
    events = pd.concat([events, test_events])
    users["email_domain"] = np.where(users.user_id >= 999_000, "company-internal.test", "customer")
    return users, events.sample(frac=1, random_state=4)   # shuffle like a real log export


if __name__ == "__main__":
    users = make_users()
    events = make_events(users)
    users, events = add_mess(users, events)
    users.to_csv(RAW / "users.csv", index=False)
    events.to_csv(RAW / "events.csv", index=False)
    print(f"users  {len(users):>8,} rows -> data/raw/users.csv")
    print(f"events {len(events):>8,} rows -> data/raw/events.csv")
