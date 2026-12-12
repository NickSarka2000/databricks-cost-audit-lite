-- Spend by product and SKU.
SELECT billing_origin_product, sku_name, usage_unit,
       SUM(usage_quantity) AS usage_quantity,
       SUM(cost)           AS cost
FROM ca_usage_priced
GROUP BY billing_origin_product, sku_name, usage_unit
ORDER BY cost DESC
