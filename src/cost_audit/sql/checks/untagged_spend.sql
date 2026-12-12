-- Visibility finding with no saving: spend missing any of the required tag keys, by workspace.
-- Untagged spend can't be charged back to a team, which is usually why nobody owns cutting it.
WITH t AS (
  SELECT workspace_id, cost,
         exists(split(:required_tags, ','), k -> try_element_at(custom_tags, trim(k)) IS NULL) AS untagged
  FROM ca_usage_priced
)
SELECT
  'untagged_spend'                         AS check_id,
  workspace_id,
  'workspace'                              AS resource_type,
  COALESCE(workspace_id, 'account')        AS resource_id,
  COALESCE(concat('Workspace ', workspace_id), 'Account-level usage (no workspace)') AS resource_name,
  CAST(NULL AS STRING)                     AS owner,
  SUM(CASE WHEN untagged THEN cost ELSE 0 END) AS window_cost,
  CAST(NULL AS DOUBLE)                     AS est_savings_window,
  format_string('%.0f%% of this spend lacks tag(s): %s.',
                100 * SUM(CASE WHEN untagged THEN cost ELSE 0 END) / NULLIF(SUM(cost), 0),
                :required_tags) AS evidence
FROM t
GROUP BY workspace_id
HAVING SUM(CASE WHEN untagged THEN cost ELSE 0 END) > 0
