-- All-purpose clusters left running while idle.
-- A minute is idle when average CPU across the cluster's nodes is under :idle_cpu_pct.
-- Recoverable time is every idle minute past :target_autoterm_minutes in each unbroken idle stretch,
-- which is what auto-termination at that setting would have cut.
WITH ap AS (
  SELECT * FROM ca_cluster_resource WHERE cluster_source IN ('UI', 'API')
),
m AS (
  SELECT cm.workspace_id, cm.cluster_id, cm.minute,
         CASE WHEN cm.cpu_pct < :idle_cpu_pct THEN 1 ELSE 0 END AS is_idle
  FROM ca_cluster_minutes cm
  JOIN ap ON cm.workspace_id = ap.workspace_id AND cm.cluster_id = ap.cluster_id
),
seq AS (
  SELECT *,
         CAST(unix_timestamp(minute) / 60 AS BIGINT)
           - ROW_NUMBER() OVER (PARTITION BY workspace_id, cluster_id, is_idle ORDER BY minute) AS grp
  FROM m
),
streaks AS (
  SELECT workspace_id, cluster_id, grp, COUNT(*) AS streak_minutes
  FROM seq WHERE is_idle = 1
  GROUP BY workspace_id, cluster_id, grp
),
idle AS (
  SELECT workspace_id, cluster_id,
         SUM(GREATEST(0, streak_minutes - :target_autoterm_minutes)) AS recoverable_minutes,
         MAX(streak_minutes) AS longest_idle_minutes
  FROM streaks GROUP BY workspace_id, cluster_id
)
SELECT
  'idle_all_purpose'                       AS check_id,
  ap.workspace_id,
  'cluster'                                AS resource_type,
  ap.cluster_id                            AS resource_id,
  ap.resource_name,
  ap.owner,
  s.cost                                   AS window_cost,
  s.cost * i.recoverable_minutes / s.active_minutes AS est_savings_window,
  format_string('Idle %d of %d running minutes; longest idle stretch %d min; auto-termination %s.',
                CAST(s.idle_minutes AS INT), CAST(s.active_minutes AS INT),
                CAST(i.longest_idle_minutes AS INT),
                CASE WHEN COALESCE(ap.auto_termination_minutes, 0) = 0 THEN 'is off'
                     ELSE concat('is ', CAST(ap.auto_termination_minutes AS STRING), ' min') END) AS evidence
FROM ap
JOIN idle i ON ap.workspace_id = i.workspace_id AND ap.cluster_id = i.cluster_id
JOIN ca_cluster_stats s ON ap.workspace_id = s.workspace_id AND ap.cluster_id = s.cluster_id
WHERE i.recoverable_minutes > 0 AND s.cost > 0
