-- Latest definition of each job (system.lakeflow.jobs is SCD2).
-- Docs: https://docs.databricks.com/aws/en/admin/system-tables/jobs
SELECT * EXCEPT (rn) FROM (
  SELECT j.*, ROW_NUMBER() OVER (PARTITION BY workspace_id, job_id ORDER BY change_time DESC) AS rn
  FROM {catalog}.lakeflow.jobs j
) WHERE rn = 1
