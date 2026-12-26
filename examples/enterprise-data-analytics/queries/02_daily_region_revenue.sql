SELECT
    o.order_date,
    COUNT(*) AS qualifying_orders,
    SUM(o.amount) AS gaap_revenue
FROM orders o
JOIN accounts a ON o.account_id = a.account_id
WHERE a.status = 'active' AND a.fy_gaap_spend >= 10000
GROUP BY o.order_date
ORDER BY o.order_date
