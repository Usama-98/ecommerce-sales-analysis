# 🧪 Checkout Redesign A/B Test: Should We Ship It?

**Experiment analysis project:** validate a 28-day A/B test with 91,000 users, measure the effect with the right statistical tests, find where the effect comes from, and turn it into a ship decision with an estimated revenue impact.

> **Decision:** ✅ **Roll out the new checkout on mobile only.** It is expected to add about **$260K a year** (95% CI: $68K–$445K). A full rollout would add only about $148K, and that estimate could plausibly be negative.

> Part of the [ecommerce-sales-analysis](../) portfolio repo (Project 2). Run all commands from inside this folder.

**Tools:** Python (pandas, SciPy, statsmodels) · SQL (DuckDB: CTEs, window functions, `FILTER`) · hypothesis testing · bootstrap · logistic regression · Jupyter

📄 **One-page summary for stakeholders:** [`reports/decision_memo.md`](reports/decision_memo.md)

---

## The experiment

An online meal-kit store tested a new **one-page checkout** (treatment) against its current **three-step checkout** (control). Users were randomly split 50/50 for 28 days.

| | |
|---|---|
| **Primary metric** | Purchase conversion (purchasers ÷ users) |
| **Secondary metric** | Revenue per user (RPU) |
| **Guardrail metric** | Average order value (AOV). The new design removes the add-on upsell step. |
| **Significance level** | α = 0.05, two-sided |

## 1. Can we trust the data? ✅

The results only mean something if the experiment itself ran correctly. I checked that first.

| Check | Result |
|---|---|
| Internal / test accounts | 25 removed |
| Duplicate events (client retries) | 1,500 removed |
| **Users who saw both variants** | **736 removed**. These users would blur the difference between the groups. |
| Events logged before assignment | 60 removed (clock skew) |
| **Sample ratio mismatch** (χ² test) | 45,524 vs 45,740 users, p = 0.47. The split is healthy. |
| **Power** | With 45.5K users per group, the test can detect a lift of **8.3%** or more with 80% power. |

## 2. Results

| Metric | Control | Treatment | Lift (95% CI) | p-value | Verdict |
|---|---|---|---|---|---|
| **Conversion** | 4.99% | 5.42% | **+8.5%** (+2.6% to +14.6%) | **0.004** | ✅ Significant |
| Revenue per user | $3.33 | $3.50 | +5.3% (−$0.02 to +$0.37) | 0.088 | ⚠️ Not conclusive |
| Avg order value | $66.60 | $64.64 | **−2.9%** | **0.005** | 🔻 Guardrail worse |

![Funnel](reports/figures/01_funnel.png)

The two groups behave the same until checkout. After that, the new design converts more users, and the gap held steady for all 28 days:

![Cumulative conversion](reports/figures/02_cumulative_conversion.png)

## 3. Where does the lift come from?

![Segment lift](reports/figures/03_segment_lift.png)

- **Mobile conversion: +18% (p_Holm < 0.001). Desktop: +0.6%, no effect.** The one-page layout removes friction on small screens.
- The p-values are adjusted with the **Holm** method because 9 segments were tested. Without the adjustment, Direct and Returning users would look significant (p < 0.05), but they don't survive the correction.
- A **logistic regression** that controls for user type and traffic source confirms the variant × device interaction (odds ratio 1.19, p = 0.004).

## 4. Is the effect lasting? (Novelty check)

![Weekly lift](reports/figures/04_weekly_lift.png)

Week 1 showed a +14% lift, probably because the design was new to users. In weeks 2–4 it settled at **+6.6% overall** (the confidence interval just touches zero) and **+18% on mobile** (CI +8% to +30%). **I forecast from weeks 2–4 only.**

## 5. Revenue impact

![Bootstrap RPU](reports/figures/05_revenue_per_user_bootstrap.png)

Revenue per user is very skewed (95% of users spend $0), so I used a **bootstrap** (2,000 resamples) for the confidence interval and a Welch t-test as a cross-check.

| Option | Annual incremental revenue (weeks 2–4 basis) |
|---|---|
| Ship to everyone | ~$148K. The 95% CI runs from **−$120K** to +$419K. |
| **Ship to mobile only** | **~$260K (95% CI: $68K to $445K)** |

Mobile-only is the better choice: mobile RPU rises **+15%**, while desktop RPU falls **−5%**. Desktop gets no conversion lift and still loses the upsell.

## 💡 Recommendations

1. **Ship the one-page checkout to mobile users now.** The impact is positive and the whole confidence interval is above zero.
2. **Keep desktop on the current checkout** and test a version of the new design that keeps the add-on upsell (watching AOV).
3. **Monitor mobile conversion for the next 4–6 weeks** to confirm that the steady-state lift holds.
4. **Fix the assignment bug** that exposed 0.8% of users to both variants before the next experiment.

---

## 🗂️ Project structure

```
ab-test-checkout-analysis/
├── src/
│   ├── generate_data.py     # simulates the experiment logs (fixed seed)
│   ├── clean.py             # validation checks → one row per user
│   └── analysis.py          # SRM, power, z-tests, bootstrap, Holm, logit, charts
├── sql/funnel_queries.sql   # funnel, revenue, segment and daily queries (DuckDB)
├── notebooks/ab_test_walkthrough.ipynb
├── reports/
│   ├── decision_memo.md     # one-page summary for stakeholders
│   ├── figures/             # 5 charts
│   ├── results.json         # every number quoted above
│   ├── segment_results.csv
│   ├── logit_summary.txt
│   └── data_quality_log.md
├── data/sample_user_level.csv   # 1,000-row preview (full data built by run_all.py)
├── run_all.py
└── requirements.txt
```

## ▶️ How to run

```bash
pip install -r requirements.txt
python run_all.py
jupyter notebook notebooks/ab_test_walkthrough.ipynb
```

The full raw data (about 27 MB) isn't stored in the repo. `run_all.py` rebuilds it exactly in a few seconds.

## 📝 About the data

The data is **synthetic**. It is generated with a fixed random seed so that anyone can reproduce the results exactly. The device effect, novelty decay, AOV trade-off and data-quality problems were built in on purpose. The point of the project is to show the method: validate first, choose the right test for each metric, correct for multiple comparisons, and make a decision that accounts for uncertainty.
