-- Spend by cluster. Job clusters are rolled up to their job.
SELECT u.workspace_id,
       COALESCE(r.resource_type, 'cluster')         AS resource_type,
       COALESCE(r.resource_id, u.cluster_id)        AS resource_id,
       COALESCE(r.resource_name, u.cluster_id)      AS resource_name,
       FIRST(r.cluster_source, TRUE)                AS cluster_source,
       FIRST(r.owner, TRUE)                         AS owner,
       COUNT(DISTINCT u.cluster_id)                 AS clusters,
       SUM(u.cost)                                  AS cost
FROM ca_usage_priced u
LEFT JOIN ca_cluster_resource r ON u.workspace_id = r.workspace_id AND u.cluster_id = r.cluster_id
WHERE u.cluster_id IS NOT NULL
GROUP BY u.workspace_id, COALESCE(r.resource_type, 'cluster'), COALESCE(r.resource_id, u.cluster_id),
         COALESCE(r.resource_name, u.cluster_id)
ORDER BY cost DESC
