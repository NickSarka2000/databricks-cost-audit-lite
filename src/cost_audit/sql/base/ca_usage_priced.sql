-- Every billing record in the audit window, priced at list price.
-- RETRACTION records carry negative quantities, so plain SUMs give the corrected total.
-- Docs: https://docs.databricks.com/aws/en/admin/system-tables/billing
--       https://docs.databricks.com/aws/en/admin/system-tables/pricing
SELECT
  u.record_id,
  u.workspace_id,
  u.sku_name,
  u.cloud,
  u.usage_start_time,
  u.usage_end_time,
  u.usage_date,
  CAST(u.usage_quantity AS DOUBLE)               AS usage_quantity,
  u.usage_unit,
  u.record_type,
  u.billing_origin_product,
  u.usage_metadata.cluster_id                    AS cluster_id,
  u.usage_metadata.warehouse_id                  AS warehouse_id,
  u.usage_metadata.job_id                        AS job_id,
  u.usage_metadata.job_run_id                    AS job_run_id,
  u.usage_metadata.dlt_pipeline_id               AS dlt_pipeline_id,
  u.usage_metadata.node_type                     AS node_type,
  u.identity_metadata.run_as                     AS run_as,
  u.custom_tags,
  COALESCE(u.product_features.is_photon, FALSE)     AS is_photon,
  COALESCE(u.product_features.is_serverless, FALSE) AS is_serverless,
  CAST(COALESCE(p.pricing.effective_list.default, p.pricing.default) AS DOUBLE) AS unit_list_price,
  CAST(u.usage_quantity AS DOUBLE)
    * CAST(COALESCE(p.pricing.effective_list.default, p.pricing.default) AS DOUBLE)
    * (1 - :discount_rate)                       AS cost
FROM {catalog}.billing.usage u
LEFT JOIN {catalog}.billing.list_prices p
  ON  u.sku_name = p.sku_name
  AND u.cloud = p.cloud
  AND u.usage_unit = p.usage_unit
  AND p.currency_code = :currency_code
  AND u.usage_start_time >= p.price_start_time
  AND (p.price_end_time IS NULL OR u.usage_start_time < p.price_end_time)
WHERE u.usage_date >= CAST(:start_date AS DATE)
  AND u.usage_date <  CAST(:end_date AS DATE)
