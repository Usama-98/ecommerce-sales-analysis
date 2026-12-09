-- =====================================================================
-- Funnel & experiment queries (DuckDB SQL, run directly on the cleaned CSVs).
-- Each query starts with "-- name:" so src/analysis.py can run it by name.
-- =====================================================================

-- name: funnel_by_variant
-- How many users reach each step, and what is the step-to-step conversion?
WITH steps AS (
    SELECT variant,
           COUNT(*)              AS users,
           SUM(add_to_cart)      AS carts,
           SUM(begin_checkout)   AS checkouts,
           SUM(purchase)         AS purchases
    FROM user_level
    GROUP BY variant
)
SELECT variant, users, carts, checkouts, purchases,
       ROUND(100.0 * carts     / users,     2) AS view_to_cart_pct,
       ROUND(100.0 * checkouts / carts,     2) AS cart_to_checkout_pct,
       ROUND(100.0 * purchases / checkouts, 2) AS checkout_to_purchase_pct,
       ROUND(100.0 * purchases / users,     2) AS overall_conversion_pct
FROM steps
ORDER BY variant;

-- name: revenue_by_variant
-- Revenue per user (all users) and average order value (buyers only).
SELECT variant,
       COUNT(*)                                          AS users,
       SUM(purchase)                                     AS orders,
       ROUND(SUM(revenue), 0)                            AS revenue,
       ROUND(SUM(revenue) / COUNT(*), 3)                 AS revenue_per_user,
       ROUND(SUM(revenue) / NULLIF(SUM(purchase), 0), 2) AS avg_order_value
FROM user_level
GROUP BY variant
ORDER BY variant;

-- name: conversion_by_segment
-- Conversion per variant within each segment, pivoted side by side.
WITH seg AS (
    SELECT 'device' AS dimension, device AS segment, variant, purchase FROM user_level
    UNION ALL
    SELECT 'user_type', user_type, variant, purchase FROM user_level
    UNION ALL
    SELECT 'traffic_source', traffic_source, variant, purchase FROM user_level
)
SELECT dimension, segment,
       COUNT(*) FILTER (WHERE variant = 'control')                       AS control_users,
       COUNT(*) FILTER (WHERE variant = 'treatment')                     AS treatment_users,
       ROUND(100.0 * AVG(purchase) FILTER (WHERE variant = 'control'), 2)   AS control_cr_pct,
       ROUND(100.0 * AVG(purchase) FILTER (WHERE variant = 'treatment'), 2) AS treatment_cr_pct
FROM seg
GROUP BY dimension, segment
ORDER BY dimension, segment;

-- name: daily_conversion
-- Daily and cumulative conversion by variant (to look for novelty effects).
WITH d AS (
    SELECT test_day, variant, COUNT(*) AS users, SUM(purchase) AS purchases
    FROM user_level
    GROUP BY test_day, variant
)
SELECT test_day, variant, users, purchases,
       ROUND(100.0 * purchases / users, 3) AS daily_cr_pct,
       ROUND(100.0 * SUM(purchases) OVER w / SUM(users) OVER w, 3) AS cumulative_cr_pct
FROM d
WINDOW w AS (PARTITION BY variant ORDER BY test_day
             ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
ORDER BY test_day, variant;

-- name: time_to_purchase
-- Median minutes from first product view to purchase (a UX speed check).
WITH t AS (
    SELECT user_id, variant,
           MIN(event_ts) FILTER (WHERE event_name = 'product_view') AS first_view,
           MIN(event_ts) FILTER (WHERE event_name = 'purchase')     AS first_purchase
    FROM events_clean
    GROUP BY user_id, variant
)
SELECT variant,
       COUNT(*) AS buyers,
       ROUND(MEDIAN(date_diff('second', first_view, first_purchase)) / 60.0, 1) AS median_minutes
FROM t
WHERE first_purchase IS NOT NULL
GROUP BY variant
ORDER BY variant;
