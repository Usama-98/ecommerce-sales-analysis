"""
Run the business-question SQL, plus Python-side analysis (RFM segmentation,
cohort retention), and export charts + an Excel workbook for stakeholders.

Outputs:
  reports/figures/*.png
  reports/analysis_results.xlsx   (one sheet per question)
  reports/metrics.json            (headline numbers used in the README)
"""
from pathlib import Path
import json
import re
import sqlite3

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import pandas as pd
import seaborn as sns

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "processed" / "ecommerce.db"
FIG = ROOT / "reports" / "figures"
FIG.mkdir(parents=True, exist_ok=True)

BLUE, GREY, ORANGE = "#2563EB", "#9CA3AF", "#EA580C"
sns.set_theme(style="whitegrid", font_scale=1.0)
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False,
                     "figure.dpi": 110, "savefig.bbox": "tight"})
money = mtick.FuncFormatter(lambda x, _: f"${x/1e6:.1f}M" if x >= 1e6 else f"${x/1e3:.0f}K")


def run_sql(con):
    text = (ROOT / "sql" / "02_business_questions.sql").read_text()
    blocks = re.findall(r"-- name: (\w+)\n(.*?)(?=\n-- name:|\Z)", text, re.S)
    return {name: pd.read_sql(q, con) for name, q in blocks}


# ---------------------------------------------------------------- RFM
def rfm_segments(sales: pd.DataFrame) -> pd.DataFrame:
    d = sales[sales.net_revenue > 0]
    snapshot = d.order_date.max() + pd.Timedelta(days=1)
    rfm = d.groupby("customer_id").agg(
        recency=("order_date", lambda s: (snapshot - s.max()).days),
        frequency=("order_id", "nunique"),
        monetary=("net_revenue", "sum"))
    rfm["R"] = pd.qcut(rfm.recency, 4, labels=[4, 3, 2, 1]).astype(int)
    rfm["F"] = pd.qcut(rfm.frequency.rank(method="first"), 4, labels=[1, 2, 3, 4]).astype(int)
    rfm["M"] = pd.qcut(rfm.monetary, 4, labels=[1, 2, 3, 4]).astype(int)

    def label(r):
        if r.R >= 3 and r.F >= 3 and r.M >= 3: return "Champions"
        if r.R >= 3 and r.F >= 2:               return "Loyal"
        if r.R >= 3:                            return "New / Promising"
        if r.R == 2 and r.F >= 3:               return "At Risk"
        if r.R <= 2 and r.M >= 3:               return "Can't Lose"
        return "Hibernating"
    rfm["segment"] = rfm.apply(label, axis=1)
    return rfm


# ---------------------------------------------------------------- cohorts
def cohort_retention(sales: pd.DataFrame) -> pd.DataFrame:
    d = sales[sales.status == "Delivered"][["customer_id", "order_date"]].drop_duplicates()
    d["order_q"] = d.order_date.dt.to_period("Q")
    d["cohort"] = d.groupby("customer_id").order_q.transform("min")
    d["q_index"] = (d.order_q - d.cohort).apply(lambda x: x.n)
    counts = d.groupby(["cohort", "q_index"]).customer_id.nunique().unstack()
    return counts.div(counts[0], axis=0)


# ---------------------------------------------------------------- charts
def charts(r, rfm, retention):
    # 1. Monthly revenue trend
    m = r["monthly_revenue"].copy()
    m["order_month"] = pd.to_datetime(m.order_month)
    fig, ax = plt.subplots(figsize=(11, 4.5))
    ax.bar(m.order_month, m.revenue, width=20, color=BLUE, alpha=.35, label="Monthly revenue")
    ax.plot(m.order_month, m.rolling_3m_avg, color=BLUE, lw=2.5, label="3-month rolling avg")
    for d in m[m.order_month.dt.month.isin([11, 12])].order_month:
        ax.axvspan(d - pd.Timedelta(days=12), d + pd.Timedelta(days=12), color=ORANGE, alpha=.08)
    ax.yaxis.set_major_formatter(money)
    ax.set_title("Revenue grew 90% year over year, with a holiday peak every Nov–Dec", loc="left", fontweight="bold")
    ax.legend(frameon=False, loc="upper left")
    fig.savefig(FIG / "01_monthly_revenue.png"); plt.close(fig)

    # 2. Category revenue vs margin
    c = r["category_performance"]
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.scatter(c.revenue, c.margin_pct, s=c.return_rate_pct * 120, color=BLUE, alpha=.6, edgecolor="white")
    for _, row in c.iterrows():
        ax.annotate(f"{row.category}\n({row.return_rate_pct}% returns)", (row.revenue, row.margin_pct),
                    textcoords="offset points", xytext=(10, -4), fontsize=9)
    ax.xaxis.set_major_formatter(money); ax.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax.set_xlabel("Net revenue"); ax.set_ylabel("Gross margin")
    ax.set_title("Electronics brings the revenue; Fashion & Beauty bring the margin\n(bubble size = return rate)",
                 loc="left", fontweight="bold")
    fig.savefig(FIG / "02_category_revenue_vs_margin.png"); plt.close(fig)

    # 3. Channel LTV + repeat rate
    ch = r["channel_value"].query("acquisition_channel != 'Unknown'").sort_values("avg_ltv")
    fig, ax = plt.subplots(figsize=(9, 4.5))
    colors = [BLUE if v >= ch.avg_ltv.median() else GREY for v in ch.avg_ltv]
    ax.barh(ch.acquisition_channel, ch.avg_ltv, color=colors)
    for i, (v, rr) in enumerate(zip(ch.avg_ltv, ch.repeat_rate_pct)):
        ax.text(v + 10, i, f"${v:,.0f}  ·  {rr:.0f}% repeat", va="center", fontsize=9)
    ax.set_xlim(0, ch.avg_ltv.max() * 1.35); ax.set_xlabel("Average customer lifetime value")
    ratio = ch.set_index("acquisition_channel").avg_ltv
    ax.set_title(f"Referral customers are worth {ratio['Referral'] / ratio['Paid Ads']:.1f}× Paid Ads customers",
                 loc="left", fontweight="bold")
    fig.savefig(FIG / "03_channel_ltv.png"); plt.close(fig)

    # 4. Discount impact
    di = r["discount_impact"]
    fig, ax1 = plt.subplots(figsize=(8, 4.5))
    ax1.bar(di.discount, di.avg_order_value, color=GREY, label="Avg order value")
    ax1.set_ylabel("Avg order value ($)")
    ax2 = ax1.twinx(); ax2.grid(False)
    ax2.plot(di.discount, di.margin_pct, color=ORANGE, marker="o", lw=2.5, label="Gross margin %")
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter()); ax2.set_ylim(0, di.margin_pct.max() * 1.3)
    ax1.set_xlabel("Discount applied")
    ax1.set_title("Deeper discounts don't raise basket size — they just erase margin", loc="left", fontweight="bold")
    fig.legend(loc="upper right", bbox_to_anchor=(0.88, 0.85), frameon=False)
    fig.savefig(FIG / "04_discount_impact.png"); plt.close(fig)

    # 5. RFM segments
    seg = rfm.groupby("segment").agg(customers=("monetary", "size"), revenue=("monetary", "sum"))
    seg["rev_share"] = seg.revenue / seg.revenue.sum() * 100
    seg["cust_share"] = seg.customers / seg.customers.sum() * 100
    seg = seg.sort_values("rev_share")
    fig, ax = plt.subplots(figsize=(9, 4.5))
    y = range(len(seg))
    ax.barh([i + .2 for i in y], seg.cust_share, height=.4, color=GREY, label="% of customers")
    ax.barh([i - .2 for i in y], seg.rev_share, height=.4, color=BLUE, label="% of revenue")
    ax.set_yticks(list(y)); ax.set_yticklabels(seg.index)
    ax.xaxis.set_major_formatter(mtick.PercentFormatter())
    ax.legend(frameon=False, loc="lower right")
    ax.set_title("RFM segments: a small group of Champions drives a large share of revenue", loc="left", fontweight="bold")
    fig.savefig(FIG / "05_rfm_segments.png"); plt.close(fig)

    # 6. Cohort retention heatmap
    ret = retention.copy()
    ret.index = ret.index.astype(str)
    fig, ax = plt.subplots(figsize=(10, 5))
    sns.heatmap(ret * 100, annot=True, fmt=".0f", cmap="Blues", cbar_kws={"label": "% retained"},
                ax=ax, vmin=0, vmax=60, mask=ret.isna())
    ax.grid(False); ax.set_xlabel("Quarters since first purchase"); ax.set_ylabel("First-purchase cohort")
    ax.set_title("Quarterly cohort retention (%)", loc="left", fontweight="bold")
    fig.savefig(FIG / "06_cohort_retention.png"); plt.close(fig)

    # 7. Cancellation by payment
    cp = r["cancellation_by_payment"]
    fig, ax = plt.subplots(figsize=(7, 3.8))
    ax.bar(cp.payment_method, cp.cancel_rate_pct,
           color=[ORANGE if p == "COD" else GREY for p in cp.payment_method])
    ax.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax.set_title("Cash-on-delivery orders are cancelled ~3× as often", loc="left", fontweight="bold")
    fig.savefig(FIG / "07_cancellation_by_payment.png"); plt.close(fig)
    return seg


def main():
    con = sqlite3.connect(DB)
    r = run_sql(con)
    sales = pd.read_sql("SELECT * FROM v_sales", con, parse_dates=["order_date"])
    rfm = rfm_segments(sales)
    retention = cohort_retention(sales)
    seg = charts(r, rfm, retention)

    with pd.ExcelWriter(ROOT / "reports" / "analysis_results.xlsx") as xw:
        for name, df in r.items():
            df.to_excel(xw, sheet_name=name[:31], index=False)
        seg.round(1).to_excel(xw, sheet_name="rfm_segments")
        rfm.reset_index().to_excel(xw, sheet_name="rfm_customers", index=False)
        (retention * 100).round(1).rename(index=str).to_excel(xw, sheet_name="cohort_retention")

    k = r["kpi_summary"].set_index("year")
    ch = r["channel_value"].set_index("acquisition_channel")
    cat = r["category_performance"].set_index("category")
    di = r["discount_impact"].set_index("discount")
    cp = r["cancellation_by_payment"].set_index("payment_method")
    metrics = {
        "revenue_2023": float(k.loc["2023", "revenue"]), "revenue_2024": float(k.loc["2024", "revenue"]),
        "yoy_growth_pct": round(100 * (k.loc["2024", "revenue"] / k.loc["2023", "revenue"] - 1), 1),
        "gross_margin_2024": float(k.loc["2024", "gross_margin_pct"]),
        "aov_2024": float(k.loc["2024", "avg_order_value"]),
        "electronics_rev_share": float(cat.loc["Electronics", "revenue_share_pct"]),
        "electronics_margin": float(cat.loc["Electronics", "margin_pct"]),
        "fashion_margin": float(cat.loc["Fashion", "margin_pct"]),
        "fashion_return_rate": float(cat.loc["Fashion", "return_rate_pct"]),
        "referral_ltv": float(ch.loc["Referral", "avg_ltv"]), "paid_ltv": float(ch.loc["Paid Ads", "avg_ltv"]),
        "referral_repeat": float(ch.loc["Referral", "repeat_rate_pct"]),
        "paid_repeat": float(ch.loc["Paid Ads", "repeat_rate_pct"]),
        "margin_0_disc": float(di.loc["0%", "margin_pct"]), "margin_20_disc": float(di.loc["20%", "margin_pct"]),
        "aov_0_disc": float(di.loc["0%", "avg_order_value"]), "aov_20_disc": float(di.loc["20%", "avg_order_value"]),
        "cod_cancel": float(cp.loc["COD", "cancel_rate_pct"]),
        "card_cancel": float(cp.loc["Card", "cancel_rate_pct"]),
        "champions_cust_share": round(float(seg.loc["Champions", "cust_share"]), 1),
        "champions_rev_share": round(float(seg.loc["Champions", "rev_share"]), 1),
        "q1_retention_avg": round(float(retention[1].mean() * 100), 1),
    }
    (ROOT / "reports" / "metrics.json").write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))
    print(seg.round(1))


if __name__ == "__main__":
    main()
