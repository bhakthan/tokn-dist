SELECT
    a.region,
    a.segment,
    COUNT(*) AS order_count,
    SUM(o.amount) AS gaap_revenue
FROM orders o
JOIN accounts a ON o.account_id = a.account_id
WHERE o.order_date = '2026-03-10'
  AND a.status = 'active'
  AND a.fy_gaap_spend >= 10000
GROUP BY a.region, a.segment
ORDER BY gaap_revenue DESC, a.region, a.segment
