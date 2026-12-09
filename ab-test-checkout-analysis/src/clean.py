"""
Validate and clean the raw experiment logs, then build one analysis row per user.

Checks performed (results written to reports/data_quality_log.md):
  1. Remove internal / test accounts
  2. Remove exact duplicate events (client retries)
  3. Remove users exposed to both variants (contaminated assignment)
  4. Drop events timestamped before the user's assignment
Output: data/processed/events_clean.csv and user_level.csv
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)
STEPS = ["product_view", "add_to_cart", "begin_checkout", "purchase"]
log = []


def note(check, n, action):
    log.append(f"| {check} | {n:,} | {action} |")


def main():
    users = pd.read_csv(RAW / "users.csv", parse_dates=["assigned_at"])
    events = pd.read_csv(RAW / "events.csv", parse_dates=["event_ts"])

    test = users.email_domain.ne("customer")
    note("Internal / test accounts", int(test.sum()), "Users removed")
    users = users[~test]
    events = events[events.user_id.isin(users.user_id)]

    dup = events.duplicated()
    note("Duplicate event rows (client retries)", int(dup.sum()), "Rows removed")
    events = events[~dup]

    n_var = events.groupby("user_id").variant.nunique()
    both = n_var[n_var > 1].index
    note("Users exposed to both variants", len(both), "Users removed (contaminated)")
    users = users[~users.user_id.isin(both)]
    events = events[events.user_id.isin(users.user_id)]

    events = events.merge(users[["user_id", "assigned_at"]], on="user_id")
    early = events.event_ts < events.assigned_at
    note("Events logged before assignment", int(early.sum()), "Rows removed (clock skew)")
    events = events[~early].drop(columns="assigned_at")

    mismatch = events.merge(users[["user_id", "variant"]], on="user_id", suffixes=("", "_u"))
    n_mis = int((mismatch.variant != mismatch.variant_u).sum())
    note("Event variant differs from assigned variant", n_mis, "Should be 0 after cleaning")

    # One row per user: did they reach each funnel step, and how much did they spend?
    reached = (events.assign(v=1).pivot_table(index="user_id", columns="event_name",
                                               values="v", aggfunc="max", fill_value=0)
               .reindex(columns=STEPS, fill_value=0))
    revenue = events.groupby("user_id").revenue.sum().rename("revenue")
    user_level = (users.drop(columns="email_domain").set_index("user_id")
                  .join(reached).join(revenue).fillna({**{s: 0 for s in STEPS}, "revenue": 0}))
    user_level[STEPS] = user_level[STEPS].astype(int)
    user_level["test_day"] = (user_level.assigned_at.dt.normalize()
                              - user_level.assigned_at.min().normalize()).dt.days + 1
    user_level = user_level.reset_index()

    events.to_csv(OUT / "events_clean.csv", index=False)
    user_level.to_csv(OUT / "user_level.csv", index=False)
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "data_quality_log.md").write_text(
        "# Data Quality Log\n\nChecks run by `src/clean.py` before any statistics.\n\n"
        "| Check | Count | Action |\n|---|---|---|\n" + "\n".join(log) +
        f"\n\n**Final analysis population:** {len(user_level):,} users, {len(events):,} events.\n")
    print("\n".join(log))
    print(f"users in analysis: {len(user_level):,}")


if __name__ == "__main__":
    main()
