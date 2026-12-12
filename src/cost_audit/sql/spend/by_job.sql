-- Spend by job, with the job's current name and run-as identity.
SELECT u.workspace_id, u.job_id, j.name AS job_name, j.run_as,
       COUNT(DISTINCT u.job_run_id) AS runs,
       SUM(u.usage_quantity)        AS usage_quantity,
       SUM(u.cost)                  AS cost
FROM ca_usage_priced u
LEFT JOIN ca_jobs_latest j ON u.workspace_id = j.workspace_id AND u.job_id = j.job_id
WHERE u.job_id IS NOT NULL
GROUP BY u.workspace_id, u.job_id, j.name, j.run_as
ORDER BY cost DESC
