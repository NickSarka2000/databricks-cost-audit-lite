-- Spend by SQL warehouse.
SELECT u.workspace_id, u.warehouse_id, w.warehouse_name, w.warehouse_type, w.warehouse_size,
       w.auto_stop_minutes, SUM(u.cost) AS cost
FROM ca_usage_priced u
LEFT JOIN ca_warehouses_latest w ON u.workspace_id = w.workspace_id AND u.warehouse_id = w.warehouse_id
WHERE u.warehouse_id IS NOT NULL
GROUP BY u.workspace_id, u.warehouse_id, w.warehouse_name, w.warehouse_type, w.warehouse_size, w.auto_stop_minutes
ORDER BY cost DESC
