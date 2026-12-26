SELECT account_id, account_name, region, segment, fy_gaap_spend
FROM accounts
WHERE status = 'active' AND fy_gaap_spend >= 10000
ORDER BY account_id
