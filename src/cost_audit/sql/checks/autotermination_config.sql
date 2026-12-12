-- Configuration finding with no dollar figure of its own: all-purpose clusters with auto-termination
-- off or longer than :max_autoterm_minutes. The dollar impact shows up in idle_all_purpose.
SELECT
  'autotermination_config'                 AS check_id,
  r.workspace_id,
  'cluster'                                AS resource_type,
  r.cluster_id                             AS resource_id,
  r.resource_name,
  r.owner,
  COALESCE(s.cost, 0)                      AS window_cost,
  CAST(NULL AS DOUBLE)                     AS est_savings_window,
  CASE WHEN COALESCE(r.auto_termination_minutes, 0) = 0 THEN 'Auto-termination is off.'
       ELSE concat('Auto-termination is ', CAST(r.auto_termination_minutes AS STRING), ' minutes.') END AS evidence
FROM ca_cluster_resource r
JOIN ca_clusters_latest c ON r.workspace_id = c.workspace_id AND r.cluster_id = c.cluster_id
LEFT JOIN (SELECT workspace_id, cluster_id, SUM(cost) AS cost FROM ca_usage_priced
           WHERE cluster_id IS NOT NULL GROUP BY workspace_id, cluster_id) s
  ON r.workspace_id = s.workspace_id AND r.cluster_id = s.cluster_id
WHERE r.cluster_source IN ('UI', 'API')
  AND c.delete_time IS NULL
  AND (COALESCE(r.auto_termination_minutes, 0) = 0 OR r.auto_termination_minutes > :max_autoterm_minutes)
