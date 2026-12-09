# 🛒 E-Commerce Sales & Customer Analytics

**End-to-end data analyst project:** messy raw data → cleaning in Python → SQL analysis → customer segmentation and cohort retention → charts, an Excel report and business recommendations.

> **Business question:** *Revenue grew 90% year over year, but gross margin is only ~21%. Where does the profit really come from, which customers should we keep, and which levers should management pull?*

**Tools:** Python (pandas, matplotlib, seaborn) · SQL (SQLite: CTEs, window functions, views) · Jupyter · Excel

> 🧪 **Also in this repo — Project 2:** [**Checkout Redesign A/B Test: Should We Ship It?**](ab-test-checkout-analysis/). Covers experiment validation, hypothesis testing, bootstrap confidence intervals and segment analysis, and ends in a ship decision worth an estimated $260K a year.

---

## 📊 Key findings

| # | Finding | Evidence |
|---|---|---|
| 1 | **Revenue grew 90% YoY** ($1.38M → $2.62M), with a holiday peak every Nov–Dec | ![](reports/figures/01_monthly_revenue.png) |
| 2 | **Electronics is 62% of revenue but has only a 12% margin.** Fashion (47%) and Beauty (53%) earn much higher margins, but Fashion has the highest return rate (13.7%) | ![](reports/figures/02_category_revenue_vs_margin.png) |
| 3 | **Referral customers are worth 1.7× Paid Ads customers** ($911 vs $548 LTV; 82% vs 54% repeat rate) | ![](reports/figures/03_channel_ltv.png) |
| 4 | **20% discounts cut margin from 26% to 9%** and orders get *smaller*, not bigger (AOV $344 → $270) | ![](reports/figures/04_discount_impact.png) |
| 5 | **Champions are 18% of customers but bring in 35% of revenue.** At Risk and Can't Lose customers hold another 42% of revenue | ![](reports/figures/05_rfm_segments.png) |
| 6 | **Only ~36% of new customers buy again in the next quarter**, and retention keeps falling after that | ![](reports/figures/06_cohort_retention.png) |
| 7 | **Cash-on-delivery orders are cancelled 3× as often** as card orders (12.0% vs 3.8%) | ![](reports/figures/07_cancellation_by_payment.png) |

## 💡 Recommendations

1. **Use targeted discounts, not blanket sales.** Cap site-wide promotions at 10%. Save deeper offers for RFM *At Risk* and *Can't Lose* customers, who hold 42% of revenue.
2. **Move acquisition spend from Paid Ads to referrals and email.** These channels bring customers with the highest lifetime value and repeat rate. Start with a give-$10/get-$10 referral programme.
3. **Improve the profit mix.** Recommend high-margin Fashion and Beauty items to Electronics buyers at checkout. Add size guides and fit reviews to bring Fashion returns down.
4. **Win customers back in the first 90 days.** Most churn happens after the first order. Send an automated email series around day 30, 60 and 90.
5. **Reduce cash-on-delivery losses.** Ask for a small prepaid deposit or confirm COD orders by SMS.

**Estimated impact (illustrative):** if 20% discounts were capped at 10%, the orders that got 20% off would earn roughly 10 percentage points more margin.

---

## 🗂️ Project structure

```
ecommerce-sales-analysis/
├── data/
│   ├── raw/                    # messy source CSVs (generated)
│   └── processed/              # cleaned CSVs + SQLite database
├── sql/
│   ├── 01_schema_views.sql     # analytical view v_sales (revenue, COGS, profit)
│   └── 02_business_questions.sql  # 8 business questions in SQL
├── src/
│   ├── generate_data.py        # builds a realistic, intentionally messy dataset
│   ├── clean.py                # cleaning + logging + load to SQLite
│   └── analysis.py             # SQL runner, RFM, cohorts, charts, Excel export
├── notebooks/
│   └── analysis_walkthrough.ipynb  # step-by-step story with outputs
├── reports/
│   ├── figures/                # 7 charts
│   ├── analysis_results.xlsx   # one sheet per question (for stakeholders)
│   ├── data_quality_log.md     # every cleaning fix and rows affected
│   └── metrics.json
├── run_all.py
└── requirements.txt
```

## 🧹 Data cleaning

The raw data has the kinds of problems analysts deal with every day. Each fix is recorded in [`reports/data_quality_log.md`](reports/data_quality_log.md):

- Removed 45 duplicate customers and 120 duplicate orders
- Converted 298 dates from `DD/MM/YYYY` to ISO format; dropped 25 orders with no date
- Standardised casing and whitespace in city, category and status fields
- Filled in missing ages with the median; labelled missing acquisition channels as `Unknown`
- Removed negative quantities, typo outliers (qty = 250) and order items whose order had been dropped

## 🧠 SQL techniques shown

`CTE`s · window functions (`LAG`, `RANK`, rolling `AVG ... ROWS BETWEEN`) · conditional aggregation (`CASE WHEN`) · multi-table `JOIN`s inside a reusable `VIEW` · subqueries for share-of-total. See [`sql/02_business_questions.sql`](sql/02_business_questions.sql).

## ▶️ How to run

```bash
pip install -r requirements.txt
python run_all.py
jupyter notebook notebooks/analysis_walkthrough.ipynb
```

## 📝 About the data

The dataset is **synthetic**. It is generated by `src/generate_data.py` with a fixed random seed, so anyone can reproduce the results exactly. It covers 6,000 customers, about 13,000 orders and about 25,900 order items from 2023 to 2024. Realistic patterns (seasonality, channel loyalty, category margins and return rates, COD cancellations) and data-quality problems were built in on purpose. The findings show the analysis method; they are not claims about a real company.
