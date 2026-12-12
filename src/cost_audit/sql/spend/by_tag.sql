-- Spend by the value of one tag key (for example team or cost_center).
SELECT COALESCE(try_element_at(custom_tags, :tag_key), '(untagged)') AS tag_value,
       SUM(cost) AS cost
FROM ca_usage_priced
GROUP BY COALESCE(try_element_at(custom_tags, :tag_key), '(untagged)')
ORDER BY cost DESC
