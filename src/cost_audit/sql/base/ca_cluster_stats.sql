-- One row per cluster: spend, running minutes, idle minutes and utilization while busy.
WITH m AS (
  SELECT *, CASE WHEN cpu_pct < :idle_cpu_pct THEN 1 ELSE 0 END AS is_idle
  FROM ca_cluster_minutes
),
util AS (
  SELECT
    workspace_id, cluster_id,
    COUNT(*)                                        AS active_minutes,
    SUM(is_idle)                                    AS idle_minutes,
    SUM(1 - is_idle)                                AS busy_minutes,
    AVG(CASE WHEN is_idle = 0 THEN cpu_pct END)     AS busy_avg_cpu,
    percentile_approx(CASE WHEN is_idle = 0 THEN cpu_pct END, 0.95) AS busy_p95_cpu,
    percentile_approx(CASE WHEN is_idle = 0 THEN mem_pct END, 0.95) AS busy_p95_mem,
    AVG(CASE WHEN is_idle = 0 AND cpu_pct < :low_cpu_pct THEN 1.0
             WHEN is_idle = 0 THEN 0.0 END)          AS busy_low_cpu_share,
    AVG(nodes)                                      AS avg_nodes
  FROM m
  GROUP BY workspace_id, cluster_id
),
spend AS (
  SELECT workspace_id, cluster_id,
         SUM(cost) AS cost,
         SUM(CASE WHEN is_photon THEN cost ELSE 0 END) AS photon_cost,
         SUM(CASE WHEN is_serverless THEN cost ELSE 0 END) AS serverless_cost
  FROM ca_usage_priced
  WHERE cluster_id IS NOT NULL
  GROUP BY workspace_id, cluster_id
)
SELECT s.*, u.active_minutes, u.idle_minutes, u.busy_minutes, u.busy_avg_cpu,
       u.busy_p95_cpu, u.busy_p95_mem, u.busy_low_cpu_share, u.avg_nodes
FROM spend s
JOIN util u ON s.workspace_id = u.workspace_id AND s.cluster_id = u.cluster_id
