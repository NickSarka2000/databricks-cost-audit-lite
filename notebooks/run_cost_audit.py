# Databricks notebook source
# MAGIC %md
# MAGIC # Databricks cost audit
# MAGIC
# MAGIC Reads the Unity Catalog system tables (`system.billing`, `system.compute`, `system.lakeflow`), finds where
# MAGIC money is being wasted, and writes a ranked report with dollar estimates.
# MAGIC
# MAGIC **Needs:** `SELECT` on `system.billing`, `system.compute` and `system.lakeflow`. Checks whose tables you
# MAGIC can't read are listed under "Checks that couldn't run" instead of failing the run.

# COMMAND ----------

dbutils.widgets.text("lookback_days", "30", "Days to audit")
dbutils.widgets.text("end_date", "", "End date, exclusive (YYYY-MM-DD, blank = today)")
dbutils.widgets.text("discount_rate", "0", "Negotiated discount off list (0-1)")
dbutils.widgets.text("currency_code", "USD", "Currency")
dbutils.widgets.text("tag_key", "team", "Tag to break spend down by")
dbutils.widgets.text("required_tags", "team", "Required tags, comma separated")
dbutils.widgets.text("output_dir", "", "Report folder, e.g. /Volumes/main/cost_audit/reports (blank = don't write)")
dbutils.widgets.text("findings_table", "", "catalog.schema.table to append findings to (blank = skip)")

# COMMAND ----------

import os
import sys

# The bundle syncs src/ next to notebooks/; make the package importable without installing it.
sys.path.insert(0, os.path.abspath(os.path.join(os.getcwd(), "..", "src")))

from cost_audit import AuditConfig, run_audit, save_findings_table
from cost_audit.report import to_html, write_report

w = dbutils.widgets.get
config = AuditConfig(
    lookback_days=int(w("lookback_days") or 30),
    end_date=w("end_date") or None,
    discount_rate=float(w("discount_rate") or 0),
    currency_code=w("currency_code") or "USD",
    tag_key=w("tag_key") or "team",
    required_tags=w("required_tags") or "team",
)
result = run_audit(spark, config)
print(f"Spend in window: ${result.total_cost:,.0f}; "
      f"estimated recoverable ${result.combined_monthly_savings():,.0f}/month; "
      f"{len(result.savings_findings())} findings; skipped: {list(result.skipped) or 'none'}")

# COMMAND ----------

displayHTML(to_html(result))

# COMMAND ----------

if w("output_dir"):
    print(write_report(result, w("output_dir")))
if w("findings_table"):
    save_findings_table(spark, result, w("findings_table"))
    print(f"Appended {len(result.findings)} findings to {w('findings_table')}")
