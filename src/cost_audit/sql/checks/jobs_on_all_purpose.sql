-- Scheduled job tasks running on all-purpose (interactive) clusters instead of jobs compute.
-- All-purpose DBUs cost several times more than jobs DBUs on the same hardware.
-- A cluster counts as all-purpose when cluster_source is UI or API, as in the Databricks docs example
-- "Find jobs running on all-purpose compute": https://docs.databricks.com/aws/en/admin/system-tables/jobs
-- All-purpose usage records don't carry the job id, so each record's cost is shared out by how much of
-- its time window overlapped a job task run on that cluster (capped at 100% of the record).
WITH ap_clusters AS (
  SELECT workspace_id, cluster_id, cluster_name
  FROM ca_clusters_latest
  WHERE cluster_source IN ('UI', 'API')
),
task_runs AS (
  SELECT t.workspace_id, t.job_id, t.period_start_time, t.period_end_time, cid AS cluster_id
  FROM {catalog}.lakeflow.job_task_run_timeline t
  LATERAL VIEW explode(t.compute_ids) e AS cid
  WHERE t.period_start_time < CAST(:end_date AS TIMESTAMP)
    AND t.period_end_time   > CAST(:start_date AS TIMESTAMP)
),
ap_usage AS (
  SELECT u.*
  FROM ca_usage_priced u
  JOIN ap_clusters c ON u.workspace_id = c.workspace_id AND u.cluster_id = c.cluster_id
  WHERE u.is_serverless = FALSE
),
overlap AS (
  SELECT u.record_id, u.workspace_id, u.cluster_id, u.sku_name, u.cloud, u.usage_unit, u.cost, r.job_id,
         GREATEST(0, unix_timestamp(LEAST(u.usage_end_time, r.period_end_time))
                   - unix_timestamp(GREATEST(u.usage_start_time, r.period_start_time)))
         / GREATEST(1, unix_timestamp(u.usage_end_time) - unix_timestamp(u.usage_start_time)) AS frac
  FROM ap_usage u
  JOIN task_runs r
    ON  u.workspace_id = r.workspace_id
    AND u.cluster_id = r.cluster_id
    AND r.period_start_time < u.usage_end_time
    AND r.period_end_time   > u.usage_start_time
),
per_record AS (
  SELECT record_id, SUM(frac) AS total_frac, LEAST(1.0, SUM(frac)) AS capped_frac
  FROM overlap GROUP BY record_id
),
attributed AS (
  SELECT o.workspace_id, o.cluster_id, o.job_id, o.sku_name, o.cloud, o.usage_unit,
         o.cost * CASE WHEN p.total_frac > 0 THEN o.frac / p.total_frac * p.capped_frac ELSE 0 END AS job_cost
  FROM overlap o JOIN per_record p ON o.record_id = p.record_id
),
ratios AS (
  SELECT ap.sku_name, ap.cloud, ap.usage_unit, jp.unit_price / ap.unit_price AS jobs_price_ratio
  FROM ca_prices_current ap
  JOIN ca_prices_current jp
    ON jp.sku_name = replace(ap.sku_name, 'ALL_PURPOSE', 'JOBS')
   AND jp.cloud = ap.cloud AND jp.usage_unit = ap.usage_unit
  WHERE ap.sku_name LIKE '%ALL_PURPOSE%' AND ap.unit_price > 0
)
SELECT
  'jobs_on_all_purpose'                                    AS check_id,
  a.workspace_id,
  'job'                                                    AS resource_type,
  a.job_id                                                 AS resource_id,
  COALESCE(FIRST(j.name, TRUE), concat('job ', a.job_id))  AS resource_name,
  FIRST(j.run_as, TRUE)                                    AS owner,
  SUM(a.job_cost)                                          AS window_cost,
  SUM(a.job_cost * (1 - COALESCE(r.jobs_price_ratio, :default_jobs_price_ratio))) AS est_savings_window,
  concat('Runs on all-purpose cluster ',
         array_join(collect_set(COALESCE(c.cluster_name, a.cluster_id)), ', '),
         '. Jobs compute lists at ',
         CAST(ROUND(100 * AVG(COALESCE(r.jobs_price_ratio, :default_jobs_price_ratio))) AS INT),
         '% of the all-purpose DBU price.')                AS evidence
FROM attributed a
LEFT JOIN ratios r ON a.sku_name = r.sku_name AND a.cloud = r.cloud AND a.usage_unit = r.usage_unit
LEFT JOIN ca_jobs_latest j ON a.workspace_id = j.workspace_id AND a.job_id = j.job_id
LEFT JOIN ap_clusters c ON a.workspace_id = c.workspace_id AND a.cluster_id = c.cluster_id
GROUP BY a.workspace_id, a.job_id
HAVING SUM(a.job_cost) > 0
