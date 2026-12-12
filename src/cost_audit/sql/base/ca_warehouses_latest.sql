-- Latest settings of each SQL warehouse.
-- Docs: https://docs.databricks.com/aws/en/admin/system-tables/warehouses
SELECT * EXCEPT (rn) FROM (
  SELECT w.*, ROW_NUMBER() OVER (PARTITION BY workspace_id, warehouse_id ORDER BY change_time DESC) AS rn
  FROM {catalog}.compute.warehouses w
) WHERE rn = 1
