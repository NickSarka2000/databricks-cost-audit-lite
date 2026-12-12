-- Latest configuration of each cluster (system.compute.clusters is a slowly changing dimension).
-- Docs: https://docs.databricks.com/aws/en/admin/system-tables/compute
SELECT * EXCEPT (rn) FROM (
  SELECT c.*, ROW_NUMBER() OVER (PARTITION BY workspace_id, cluster_id ORDER BY change_time DESC) AS rn
  FROM {catalog}.compute.clusters c
) WHERE rn = 1
