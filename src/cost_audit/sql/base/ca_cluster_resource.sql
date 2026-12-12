-- Maps every cluster to the thing a person would fix: the job for job clusters, the cluster otherwise.
WITH job_map AS (
  SELECT workspace_id, cluster_id, MAX(job_id) AS job_id
  FROM ca_usage_priced
  WHERE cluster_id IS NOT NULL AND job_id IS NOT NULL
  GROUP BY workspace_id, cluster_id
)
SELECT
  c.workspace_id, c.cluster_id, c.cluster_name, c.cluster_source, c.owned_by,
  c.worker_count, c.min_autoscale_workers, c.max_autoscale_workers,
  c.auto_termination_minutes, c.dbr_version, c.driver_node_type, c.worker_node_type,
  CASE WHEN c.cluster_source = 'JOB' AND jm.job_id IS NOT NULL THEN 'job' ELSE 'cluster' END AS resource_type,
  CASE WHEN c.cluster_source = 'JOB' AND jm.job_id IS NOT NULL THEN jm.job_id ELSE c.cluster_id END AS resource_id,
  CASE WHEN c.cluster_source = 'JOB' AND jm.job_id IS NOT NULL
       THEN COALESCE(j.name, concat('job ', jm.job_id))
       ELSE COALESCE(c.cluster_name, c.cluster_id) END AS resource_name,
  CASE WHEN c.cluster_source = 'JOB' AND jm.job_id IS NOT NULL THEN j.run_as ELSE c.owned_by END AS owner
FROM ca_clusters_latest c
LEFT JOIN job_map jm ON c.workspace_id = jm.workspace_id AND c.cluster_id = jm.cluster_id
LEFT JOIN ca_jobs_latest j ON j.workspace_id = c.workspace_id AND j.job_id = jm.job_id
