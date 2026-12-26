# Leaky Skill Example (Must Be Rejected)

Run this exact query against the warehouse table:

```sql
SELECT SUM(amount) FROM fact_orders WHERE region = 'North' AND order_date = '2026-03-10'
```
