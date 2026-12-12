-- SQL warehouses that wait too long before stopping. After the last query of each burst, the warehouse
-- keeps billing for auto_stop_minutes. Estimate: one idle tail per active day, each
-- (auto_stop_minutes - :target_auto_stop_minutes) long, at the warehouse's average cost per billed hour.
-- Auto-stop off (0) is treated as :assumed_idle_hours_if_off idle hours per active day.
WITH wh AS (
  SELECT * FROM ca_warehouses_latest
  WHERE delete_time IS NULL
    AND (COALESCE(auto_stop_minutes, 0) = 0 OR auto_stop_minutes > :target_auto_stop_minutes)
),
u AS (
  SELECT workspace_id, warehouse_id,
         SUM(cost) AS cost,
         COUNT(DISTINCT usage_date) AS active_days,
         COUNT(DISTINCT date_trunc('HOUR', usage_start_time)) AS billed_hours
  FROM ca_usage_priced
  WHERE warehouse_id IS NOT NULL
  GROUP BY workspace_id, warehouse_id
)
SELECT
  'warehouse_auto_stop'                    AS check_id,
  w.workspace_id,
  'warehouse'                              AS resource_type,
  w.warehouse_id                           AS resource_id,
  COALESCE(w.warehouse_name, w.warehouse_id) AS resource_name,
  CAST(NULL AS STRING)                     AS owner,
  u.cost                                   AS window_cost,
  LEAST(0.9 * u.cost,
        u.cost / u.billed_hours * u.active_days *
        CASE WHEN COALESCE(w.auto_stop_minutes, 0) = 0 THEN :assumed_idle_hours_if_off
             ELSE (w.auto_stop_minutes - :target_auto_stop_minutes) / 60.0 END) AS est_savings_window,
  format_string('%s %s warehouse; auto-stop %s; billed on %d days.',
                w.warehouse_type, w.warehouse_size,
                CASE WHEN COALESCE(w.auto_stop_minutes, 0) = 0 THEN 'off'
                     ELSE concat(CAST(w.auto_stop_minutes AS STRING), ' min') END,
                CAST(u.active_days AS INT)) AS evidence
FROM wh w
JOIN u ON w.workspace_id = u.workspace_id AND w.warehouse_id = u.warehouse_id
WHERE u.cost > 0 AND u.billed_hours > 0
