-- Spend by workspace.
SELECT workspace_id, SUM(cost) AS cost, SUM(CASE WHEN usage_unit = 'DBU' THEN usage_quantity ELSE 0 END) AS dbus
FROM ca_usage_priced
GROUP BY workspace_id
ORDER BY cost DESC
