# Using this project in a job search

## Resume bullets (pick 2–3)
- Built an end-to-end sales analytics pipeline in **Python and SQL** on 6K customers and 25K+ order lines. Cleaned 1,200+ data-quality problems (duplicates, mixed date formats, outliers) and kept a log of every fix.
- Wrote **8 SQL business queries** using CTEs and window functions (LAG, RANK, rolling averages). Found that 20% discounts cut gross margin from 26% to 9% without raising order value.
- Grouped customers with **RFM analysis** and **cohort retention** analysis. Found that 18% of customers ("Champions") bring in 35% of revenue, and that retention drops to about 36% after the first quarter.
- Showed that Referral customers have **1.7× the lifetime value** of Paid Ads customers, and recommended moving acquisition budget toward referrals. Presented results in charts and an Excel workbook for stakeholders.

## LinkedIn / portfolio blurb
> I analysed two years of e-commerce sales to answer one question: revenue grew 90%, so why is margin only 21%? The answer: 62% of revenue comes from low-margin Electronics, and blanket 20% discounts wipe out profit. I cleaned messy raw data in Python, answered 8 business questions in SQL, segmented customers with RFM, and finished with 5 concrete recommendations.

## Interview talking points (STAR)
- **Situation:** Revenue was growing fast, but margin was thin.
- **Task:** Find what drives profit and which levers management should pull.
- **Action:** Cleaned the data with a full audit log → built a SQL view for revenue, cost and profit → wrote 8 business queries → ran RFM and cohort analysis in Python → made charts with clear, headline-style titles.
- **Result:** Five recommendations, each with numbers behind it. The clearest one: cap discounts at 10% and target them by RFM segment.

## Questions to prepare for
- *Why median for missing age?* Age is skewed and has outliers, so the median is more robust than the mean. Only 1.5% of rows were affected.
- *Why RFM quartiles?* They are simple and easy to explain to stakeholders. As a next step, you could try k-means clustering and compare the results.
- *Limitations?* The data is synthetic. The analysis shows correlation, not causation: the discount finding should be tested with an A/B test before the policy changes. There is no marketing spend data, so channel ROI could not be calculated, only LTV.
- *What would you do next?* Build a Power BI or Tableau dashboard on top of `v_sales`, run a churn prediction model, and calculate CAC:LTV once ad spend data is available.
