-- Cluster-level utilization per minute, averaged across the driver and workers.
-- node_timeline keeps 90 days and only covers classic (non-serverless) compute.
SELECT
  workspace_id,
  cluster_id,
  date_trunc('MINUTE', start_time)               AS minute,
  AVG(cpu_user_percent + cpu_system_percent)     AS cpu_pct,
  AVG(mem_used_percent)                          AS mem_pct,
  COUNT(DISTINCT instance_id)                    AS nodes
FROM {catalog}.compute.node_timeline
WHERE start_time >= CAST(:start_date AS TIMESTAMP)
  AND start_time <  CAST(:end_date AS TIMESTAMP)
GROUP BY workspace_id, cluster_id, date_trunc('MINUTE', start_time)
