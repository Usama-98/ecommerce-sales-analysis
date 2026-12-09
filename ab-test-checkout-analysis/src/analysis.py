"""
Statistical analysis of the checkout A/B test.

Steps
  1. Run the SQL funnel queries (DuckDB) on the cleaned data
  2. Sanity checks: sample ratio mismatch (SRM), test power
  3. Primary metric: purchase conversion  -> two-proportion z-test + CIs
  4. Secondary metric: revenue per user   -> Welch t-test + bootstrap CI
     Supporting metric: average order value
  5. Segments (device, user type, source) with Holm correction
  6. Logistic regression to confirm the variant x device interaction
  7. Novelty check: lift by week
  8. Business impact estimate
Outputs: reports/figures/*.png, reports/results.json, reports/segment_results.csv
"""
from pathlib import Path
import json
import re

import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.power import NormalIndPower
from statsmodels.stats.proportion import (confint_proportions_2indep,
                                          proportion_effectsize, proportions_ztest)

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
FIG = ROOT / "reports" / "figures"
FIG.mkdir(parents=True, exist_ok=True)
ALPHA = 0.05
RNG = np.random.default_rng(11)

CTRL, TRT, GREY, RED = "#64748B", "#2563EB", "#CBD5E1", "#DC2626"
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": .3, "figure.dpi": 110,
                     "savefig.bbox": "tight", "font.size": 10})


# ------------------------------------------------------------------ helpers
def run_sql(user_level, events_clean):
    text = (ROOT / "sql" / "funnel_queries.sql").read_text()
    con = duckdb.connect()
    con.register("user_level", user_level)
    con.register("events_clean", events_clean)
    return {name: con.sql(q).df()
            for name, q in re.findall(r"-- name: (\w+)\n(.*?)(?=\n-- name:|\Z)", text, re.S)}


def conversion_test(df):
    """Two-proportion z-test on purchase, treatment vs control."""
    g = df.groupby("variant").purchase.agg(["sum", "count"])
    x_t, n_t = g.loc["treatment"]
    x_c, n_c = g.loc["control"]
    _, p = proportions_ztest([x_t, x_c], [n_t, n_c])
    lo, hi = confint_proportions_2indep(x_t, n_t, x_c, n_c, compare="diff", method="wald")
    rlo, rhi = confint_proportions_2indep(x_t, n_t, x_c, n_c, compare="ratio", method="log")
    cr_t, cr_c = x_t / n_t, x_c / n_c
    return {"control_cr": cr_c, "treatment_cr": cr_t,
            "abs_lift_pp": (cr_t - cr_c) * 100, "abs_ci_pp": [lo * 100, hi * 100],
            "rel_lift_pct": (cr_t / cr_c - 1) * 100, "rel_ci_pct": [(rlo - 1) * 100, (rhi - 1) * 100],
            "p_value": p, "n_control": int(n_c), "n_treatment": int(n_t)}


def bootstrap_diff(a, b, n_boot=2000):
    """Bootstrap distribution of mean(b) - mean(a)."""
    out = np.empty(n_boot)
    for i in range(n_boot):
        out[i] = RNG.choice(b, b.size).mean() - RNG.choice(a, a.size).mean()
    return out


# ------------------------------------------------------------------ main
def main():
    ul = pd.read_csv(PROC / "user_level.csv", parse_dates=["assigned_at"])
    ev = pd.read_csv(PROC / "events_clean.csv", parse_dates=["event_ts"])
    sql = run_sql(ul, ev)
    R = {}

    # 1. Sample ratio mismatch: was the 50/50 split honoured?
    counts = ul.variant.value_counts().reindex(["control", "treatment"])
    chi2, srm_p = stats.chisquare(counts, [counts.sum() / 2] * 2)
    R["srm"] = {"control_users": int(counts["control"]), "treatment_users": int(counts["treatment"]),
                "chi2": chi2, "p_value": srm_p, "passed": bool(srm_p > 0.001)}

    # 2. Power: smallest lift we could reliably detect with this sample
    base = ul.query("variant == 'control'").purchase.mean()
    n_per = counts.min()
    power = NormalIndPower()
    mde_h = power.solve_power(nobs1=n_per, alpha=ALPHA, power=0.8, ratio=1)
    # convert Cohen's h back to a treatment rate
    p_t = np.sin(np.arcsin(np.sqrt(base)) + mde_h / 2) ** 2
    R["power"] = {"baseline_cr": base, "users_per_group": int(n_per),
                  "mde_relative_pct": (p_t / base - 1) * 100,
                  "users_needed_for_5pct_lift": int(np.ceil(power.solve_power(
                      proportion_effectsize(base * 1.05, base), alpha=ALPHA, power=0.8)))}

    # 3. Primary metric: conversion
    R["conversion"] = conversion_test(ul)

    # 4. Revenue per user and AOV
    rev_c = ul.query("variant == 'control'").revenue.to_numpy()
    rev_t = ul.query("variant == 'treatment'").revenue.to_numpy()
    boot = bootstrap_diff(rev_c, rev_t)
    R["revenue_per_user"] = {
        "control": rev_c.mean(), "treatment": rev_t.mean(),
        "diff": rev_t.mean() - rev_c.mean(),
        "rel_lift_pct": (rev_t.mean() / rev_c.mean() - 1) * 100,
        "boot_ci": list(np.percentile(boot, [2.5, 97.5])),
        "welch_p": stats.ttest_ind(rev_t, rev_c, equal_var=False).pvalue}
    aov_c, aov_t = rev_c[rev_c > 0], rev_t[rev_t > 0]
    R["aov"] = {"control": aov_c.mean(), "treatment": aov_t.mean(),
                "rel_diff_pct": (aov_t.mean() / aov_c.mean() - 1) * 100,
                "welch_p": stats.ttest_ind(aov_t, aov_c, equal_var=False).pvalue,
                "mann_whitney_p": stats.mannwhitneyu(aov_t, aov_c).pvalue}

    # 5. Segments with Holm correction for multiple comparisons
    seg_rows = []
    for dim in ["device", "user_type", "traffic_source"]:
        for seg, d in ul.groupby(dim):
            t = conversion_test(d)
            seg_rows.append({"dimension": dim, "segment": seg, **{k: t[k] for k in
                             ["control_cr", "treatment_cr", "rel_lift_pct", "p_value",
                              "n_control", "n_treatment"]},
                             "rel_ci_low": t["rel_ci_pct"][0], "rel_ci_high": t["rel_ci_pct"][1]})
    seg = pd.DataFrame(seg_rows)
    seg["p_holm"] = multipletests(seg.p_value, method="holm")[1]
    seg["significant"] = seg.p_holm < ALPHA
    seg.round(4).to_csv(ROOT / "reports" / "segment_results.csv", index=False)

    # 6. Logistic regression: does the effect depend on device?
    model = smf.logit("purchase ~ C(variant, Treatment('control')) * C(device) "
                      "+ C(user_type) + C(traffic_source)", data=ul).fit(disp=0)
    inter = [k for k in model.params.index if ":" in k][0]
    main_eff = [k for k in model.params.index if k.startswith("C(variant") and ":" not in k][0]
    R["logit"] = {"treatment_odds_ratio_desktop": float(np.exp(model.params[main_eff])),
                  "treatment_p_desktop": float(model.pvalues[main_eff]),
                  "interaction_term": inter,
                  "interaction_odds_ratio": float(np.exp(model.params[inter])),
                  "interaction_p": float(model.pvalues[inter])}
    (ROOT / "reports" / "logit_summary.txt").write_text(str(model.summary()))

    # 7. Novelty: lift by week of the test
    ul["week"] = (ul.test_day - 1) // 7 + 1
    weekly = []
    for w, d in ul.groupby("week"):
        t = conversion_test(d)
        weekly.append({"week": int(w), "rel_lift_pct": t["rel_lift_pct"],
                       "ci_low": t["rel_ci_pct"][0], "ci_high": t["rel_ci_pct"][1],
                       "p_value": t["p_value"]})
    weekly = pd.DataFrame(weekly)
    steady = conversion_test(ul.query("week >= 2"))
    steady_mob = conversion_test(ul.query("week >= 2 and device == 'mobile'"))
    R["novelty"] = {"weekly": weekly.round(4).to_dict("records"),
                    "week1_lift_pct": float(weekly.loc[0, "rel_lift_pct"]),
                    "steady_state_lift_pct": steady["rel_lift_pct"],
                    "steady_state_ci_pct": steady["rel_ci_pct"],
                    "steady_state_p": steady["p_value"],
                    "steady_mobile_lift_pct": steady_mob["rel_lift_pct"],
                    "steady_mobile_ci_pct": steady_mob["rel_ci_pct"]}

    # 8. Business impact (conservative: steady-state weeks 2-4, revenue per user)
    w24 = ul.query("week >= 2")
    rpu = w24.groupby("variant").revenue.mean()
    rpu_mob = w24.query("device == 'mobile'").groupby("variant").revenue.mean()
    boot24 = bootstrap_diff(w24.query("variant=='control'").revenue.to_numpy(),
                            w24.query("variant=='treatment'").revenue.to_numpy())
    annual_users = len(ul) / ul.test_day.max() * 365
    mobile_share = (ul.device == "mobile").mean()
    mob = w24.query("device == 'mobile'")
    boot_mob = bootstrap_diff(mob.query("variant=='control'").revenue.to_numpy(),
                              mob.query("variant=='treatment'").revenue.to_numpy())
    rpu_desk = w24.query("device == 'desktop'").groupby("variant").revenue.mean()
    R["impact"] = {
        "annual_visitors_est": annual_users,
        "steady_rpu_diff": rpu["treatment"] - rpu["control"],
        "steady_rpu_diff_ci": list(np.percentile(boot24, [2.5, 97.5])),
        "annual_incremental_revenue": (rpu["treatment"] - rpu["control"]) * annual_users,
        "annual_incremental_revenue_low": np.percentile(boot24, 2.5) * annual_users,
        "annual_incremental_revenue_high": np.percentile(boot24, 97.5) * annual_users,
        "mobile_only_annual_incremental": (rpu_mob["treatment"] - rpu_mob["control"])
                                          * annual_users * mobile_share,
        "mobile_only_annual_low": np.percentile(boot_mob, 2.5) * annual_users * mobile_share,
        "mobile_only_annual_high": np.percentile(boot_mob, 97.5) * annual_users * mobile_share,
        "mobile_rpu_lift_pct": (rpu_mob["treatment"] / rpu_mob["control"] - 1) * 100,
        "desktop_rpu_lift_pct": (rpu_desk["treatment"] / rpu_desk["control"] - 1) * 100}

    charts(sql, R, seg, weekly, boot, ul)
    R["sql_funnel"] = sql["funnel_by_variant"].to_dict("records")
    R["sql_time_to_purchase"] = sql["time_to_purchase"].to_dict("records")

    def clean(o):
        if isinstance(o, dict): return {k: clean(v) for k, v in o.items()}
        if isinstance(o, list): return [clean(v) for v in o]
        if isinstance(o, (np.floating, float)): return round(float(o), 5)
        if isinstance(o, np.integer): return int(o)
        if isinstance(o, np.bool_): return bool(o)
        return o
    (ROOT / "reports" / "results.json").write_text(json.dumps(clean(R), indent=2))
    print(json.dumps(clean({k: v for k, v in R.items() if not k.startswith("sql")}), indent=2))
    print(seg[["dimension", "segment", "rel_lift_pct", "p_value", "p_holm", "significant"]].round(4))


# ------------------------------------------------------------------ charts
def charts(sql, R, seg, weekly, boot, ul):
    # 1. Funnel
    f = sql["funnel_by_variant"].set_index("variant")
    steps = ["users", "carts", "checkouts", "purchases"]
    labels = ["Viewed product", "Added to cart", "Began checkout", "Purchased"]
    fig, ax = plt.subplots(figsize=(9, 4.5))
    x = np.arange(len(steps))
    for i, (v, c) in enumerate([("control", CTRL), ("treatment", TRT)]):
        vals = f.loc[v, steps].astype(float) / f.loc[v, "users"] * 100
        bars = ax.bar(x + (i - .5) * .38, vals, .38, color=c, label=v.title())
        for b, val in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, val + 1, f"{val:.1f}%", ha="center", fontsize=8.5)
    ax.set_xticks(x, labels); ax.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax.set_ylabel("% of users"); ax.legend(frameon=False)
    ax.set_title("The funnel is identical until checkout, where the new design converts more",
                 loc="left", fontweight="bold")
    fig.savefig(FIG / "01_funnel.png"); plt.close(fig)

    # 2. Cumulative conversion over time
    d = sql["daily_conversion"]
    fig, ax = plt.subplots(figsize=(9, 4.2))
    for v, c in [("control", CTRL), ("treatment", TRT)]:
        s = d[d.variant == v]
        ax.plot(s.test_day, s.cumulative_cr_pct, color=c, lw=2.2, label=v.title())
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=1))
    ax.set_xlabel("Day of test"); ax.set_ylabel("Cumulative conversion")
    ax.legend(frameon=False)
    ax.set_title("Treatment stayed ahead all 28 days (a stable result, not a lucky day)",
                 loc="left", fontweight="bold")
    fig.savefig(FIG / "02_cumulative_conversion.png"); plt.close(fig)

    # 3. Segment forest plot
    s = seg.iloc[::-1].reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(9, 5))
    for i, r in s.iterrows():
        col = TRT if r.significant else GREY
        ax.plot([r.rel_ci_low, r.rel_ci_high], [i, i], color=col, lw=2.5)
        ax.plot(r.rel_lift_pct, i, "o", color=col, ms=7)
    ax.axvline(0, color="black", lw=1)
    ax.axvline(R["conversion"]["rel_lift_pct"], color=TRT, ls="--", lw=1, alpha=.6)
    ax.set_yticks(range(len(s)), [f"{r.dimension.replace('_', ' ')}: {r.segment}" for r in s.itertuples()])
    ax.xaxis.set_major_formatter(mtick.PercentFormatter())
    ax.set_xlabel("Relative lift in conversion (95% CI). Blue = significant after Holm correction")
    ax.set_title("The lift comes from mobile; desktop shows no effect", loc="left", fontweight="bold")
    fig.savefig(FIG / "03_segment_lift.png"); plt.close(fig)

    # 4. Weekly lift (novelty)
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.errorbar(weekly.week, weekly.rel_lift_pct,
                yerr=[weekly.rel_lift_pct - weekly.ci_low, weekly.ci_high - weekly.rel_lift_pct],
                fmt="o-", color=TRT, capsize=5, lw=2)
    ax.axhline(0, color="black", lw=1)
    ax.set_xticks(weekly.week, [f"Week {w}" for w in weekly.week])
    ax.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax.set_ylabel("Relative lift (95% CI)")
    ax.set_title("Week 1 lift is inflated by novelty; use weeks 2–4 for forecasting",
                 loc="left", fontweight="bold")
    fig.savefig(FIG / "04_weekly_lift.png"); plt.close(fig)

    # 5. Bootstrap revenue per user
    lo, hi = R["revenue_per_user"]["boot_ci"]
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.hist(boot, bins=50, color=TRT, alpha=.7)
    ax.axvline(0, color=RED, lw=1.5, label="No difference")
    ax.axvspan(lo, hi, color=TRT, alpha=.1, label=f"95% CI: \\${lo:.2f} to \\${hi:.2f}")
    ax.set_xlabel("Revenue per user: treatment − control ($)")
    ax.set_ylabel("Bootstrap samples"); ax.legend(frameon=False)
    ax.set_title("Revenue per user is likely up (+5%), but the CI still touches zero",
                 loc="left", fontweight="bold")
    fig.savefig(FIG / "05_revenue_per_user_bootstrap.png"); plt.close(fig)


if __name__ == "__main__":
    main()
