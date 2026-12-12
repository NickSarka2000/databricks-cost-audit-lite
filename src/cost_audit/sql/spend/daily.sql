-- Daily spend by product, for trend charts.
SELECT usage_date, billing_origin_product, SUM(cost) AS cost
FROM ca_usage_priced
GROUP BY usage_date, billing_origin_product
ORDER BY usage_date, billing_origin_product
