-- Analytical view: one row per order line with revenue, cost and profit.
-- Revenue is net of discount; cancelled orders and returned lines earn nothing.
DROP VIEW IF EXISTS v_sales;
CREATE VIEW v_sales AS
SELECT
    o.order_id,
    o.order_date,
    strftime('%Y-%m', o.order_date)                         AS order_month,
    o.customer_id,
    c.region,
    c.city,
    c.acquisition_channel,
    p.category,
    p.product_id,
    oi.quantity,
    o.discount_pct,
    o.status,
    oi.returned,
    CASE WHEN o.status = 'Delivered' AND oi.returned = 0
         THEN oi.quantity * oi.unit_price * (1 - o.discount_pct) ELSE 0 END AS net_revenue,
    CASE WHEN o.status = 'Delivered' AND oi.returned = 0
         THEN oi.quantity * p.unit_cost ELSE 0 END                         AS cogs
FROM order_items oi
JOIN orders    o ON o.order_id    = oi.order_id
JOIN customers c ON c.customer_id = o.customer_id
JOIN products  p ON p.product_id  = oi.product_id;
