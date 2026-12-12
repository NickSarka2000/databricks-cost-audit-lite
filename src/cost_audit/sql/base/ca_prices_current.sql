-- The list price in force at the end of the window, one row per SKU.
SELECT sku_name, cloud, usage_unit, unit_price
FROM (
  SELECT
    sku_name, cloud, usage_unit,
    CAST(COALESCE(pricing.effective_list.default, pricing.default) AS DOUBLE) AS unit_price,
    ROW_NUMBER() OVER (PARTITION BY sku_name, cloud, usage_unit ORDER BY price_start_time DESC) AS rn
  FROM {catalog}.billing.list_prices
  WHERE currency_code = :currency_code
    AND price_start_time < CAST(:end_date AS TIMESTAMP)
) WHERE rn = 1
