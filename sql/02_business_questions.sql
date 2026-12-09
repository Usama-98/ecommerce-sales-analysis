-- =====================================================================
-- Business questions answered in SQL (SQLite dialect).
-- Each query is separated by a "-- name:" header so src/analysis.py can
-- run them individually and export the results.
-- =====================================================================

-- name: kpi_summary
-- Q1. What are the headline KPIs for each year?
SELECT
    substr(order_date, 1, 4)                                   AS year,
    ROUND(SUM(net_revenue), 0)                                 AS revenue,
    ROUND(SUM(net_revenue - cogs), 0)                          AS gross_profit,
    ROUND(100.0 * SUM(net_revenue - cogs) / SUM(net_revenue), 1) AS gross_margin_pct,
    COUNT(DISTINCT CASE WHEN status = 'Delivered' THEN order_id END) AS orders,
    COUNT(DISTINCT customer_id)                                AS active_customers,
    ROUND(SUM(net_revenue) /
          COUNT(DISTINCT CASE WHEN status = 'Delivered' THEN order_id END), 2) AS avg_order_value
FROM v_sales
GROUP BY year
ORDER BY year;

-- name: monthly_revenue
-- Q2. How does revenue trend month over month, and what is MoM growth?
WITH m AS (
    SELECT order_month, SUM(net_revenue) AS revenue,
           COUNT(DISTINCT order_id) AS orders
    FROM v_sales GROUP BY order_month
)
SELECT order_month,
       ROUND(revenue, 0) AS revenue,
       orders,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY order_month))
             / LAG(revenue) OVER (ORDER BY order_month), 1)        AS mom_growth_pct,
       ROUND(AVG(revenue) OVER (ORDER BY order_month
             ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 0)          AS rolling_3m_avg
FROM m ORDER BY order_month;

-- name: category_performance
-- Q3. Which categories drive revenue vs. profit, and which leak via returns?
SELECT category,
       ROUND(SUM(net_revenue), 0)                                   AS revenue,
       ROUND(SUM(net_revenue - cogs), 0)                            AS gross_profit,
       ROUND(100.0 * SUM(net_revenue - cogs) / SUM(net_revenue), 1) AS margin_pct,
       ROUND(100.0 * SUM(returned) / SUM(status = 'Delivered'), 1)  AS return_rate_pct,
       ROUND(100.0 * SUM(net_revenue) / (SELECT SUM(net_revenue) FROM v_sales), 1) AS revenue_share_pct
FROM v_sales
GROUP BY category
ORDER BY revenue DESC;

-- name: region_performance
-- Q4. How do regions compare on revenue, customers and revenue per customer?
SELECT region,
       ROUND(SUM(net_revenue), 0)                          AS revenue,
       COUNT(DISTINCT customer_id)                         AS customers,
       ROUND(SUM(net_revenue) / COUNT(DISTINCT customer_id), 2) AS revenue_per_customer,
       RANK() OVER (ORDER BY SUM(net_revenue) DESC)        AS revenue_rank
FROM v_sales
GROUP BY region;

-- name: channel_value
-- Q5. Which acquisition channels bring the most valuable, loyal customers?
WITH cust AS (
    SELECT customer_id, acquisition_channel,
           SUM(net_revenue)          AS ltv,
           COUNT(DISTINCT order_id)  AS n_orders
    FROM v_sales GROUP BY customer_id, acquisition_channel
)
SELECT acquisition_channel,
       COUNT(*)                                          AS customers,
       ROUND(AVG(ltv), 2)                                AS avg_ltv,
       ROUND(AVG(n_orders), 2)                           AS avg_orders,
       ROUND(100.0 * AVG(n_orders > 1), 1)               AS repeat_rate_pct
FROM cust
GROUP BY acquisition_channel
ORDER BY avg_ltv DESC;

-- name: top_products
-- Q6. Top 10 products by gross profit (not just revenue).
SELECT product_id, category,
       SUM(CASE WHEN net_revenue > 0 THEN quantity ELSE 0 END) AS units_sold,
       ROUND(SUM(net_revenue), 0)        AS revenue,
       ROUND(SUM(net_revenue - cogs), 0) AS gross_profit
FROM v_sales
GROUP BY product_id, category
ORDER BY gross_profit DESC
LIMIT 10;

-- name: discount_impact
-- Q7. Do deeper discounts grow basket size enough to pay for themselves?
SELECT CAST(ROUND(discount_pct * 100) AS INT) || '%'          AS discount,
       COUNT(DISTINCT order_id)                               AS orders,
       ROUND(SUM(net_revenue) / COUNT(DISTINCT order_id), 2)  AS avg_order_value,
       ROUND(100.0 * SUM(net_revenue - cogs) / SUM(net_revenue), 1) AS margin_pct
FROM v_sales
WHERE status = 'Delivered'
GROUP BY discount_pct
ORDER BY discount_pct;

-- name: cancellation_by_payment
-- Q8. Is any payment method associated with more cancellations?
SELECT o.payment_method,
       COUNT(*)                                        AS orders,
       ROUND(100.0 * AVG(o.status = 'Cancelled'), 2)   AS cancel_rate_pct
FROM orders o
GROUP BY o.payment_method
ORDER BY cancel_rate_pct DESC;
