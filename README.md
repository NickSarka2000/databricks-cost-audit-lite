# Databricks cost audit (lite)

Find the most common ways a Databricks account wastes money, put a dollar figure on each, and say how to fix it.

This is the free, open-source part of a fuller Databricks cost and health audit. It covers five common,
high-confidence checks. See [Want the full audit?](#want-the-full-audit) at the end.

It reads only the Unity Catalog **system tables** (`system.billing`, `system.compute`, `system.lakeflow`), so it
needs no agents, no cloud-account access and no changes to anyone's jobs. Run it as a notebook, a scheduled job,
or from Python. It produces a ranked report (Markdown and HTML) and, optionally, a Delta table of findings so you
can track savings over time.

See [`examples/example_report.md`](examples/example_report.md) for the output on synthetic data.
The synthetic account is deliberately wasteful, so its 22% savings figure is not typical.

## What it checks

| Check | What it looks for | How the saving is estimated | Confidence |
|---|---|---|---|
| `jobs_on_all_purpose` | Scheduled job tasks running on all-purpose (interactive) clusters | Cost of the overlapping cluster time x (1 - jobs price / all-purpose price), using your own list prices | High |
| `idle_all_purpose` | All-purpose clusters left running with near-zero CPU | Idle minutes beyond a 20-minute auto-termination in each idle stretch, at the cluster's cost per minute | Medium |
| `warehouse_auto_stop` | SQL warehouses with auto-stop off or above 10 minutes | One idle tail per active day, cut to 10 minutes, at the warehouse's cost per billed hour | Medium |
| `autotermination_config` | All-purpose clusters with auto-termination off or over 60 minutes | No separate figure (counted in `idle_all_purpose`) | High |
| `untagged_spend` | Spend missing your required tags | No saving; reported as spend nobody owns | High |

Every threshold behind a number lives in [`src/cost_audit/config.py`](src/cost_audit/config.py) and is printed
in the report's "Method and assumptions" section, so a reviewer can see what produced each figure.

The headline total avoids double counting: on each resource it keeps only the largest of overlapping findings
(for example idle time and a slow auto-stop on the same resource) and never claims more than that resource's spend.

It also breaks spend down by product and SKU, workspace, job, cluster (job clusters rolled up to their job),
SQL warehouse, tag and day.

## Run it

### What you need

- A Unity Catalog workspace with the `billing`, `compute` and `lakeflow` system schemas enabled.
  `billing` is on by default; an account admin may need to enable the others
  ([docs](https://docs.databricks.com/aws/en/admin/system-tables/)).
- `SELECT` on those schemas for whoever runs the audit:

  ```sql
  GRANT USE CATALOG ON CATALOG system TO `cost-auditors`;
  GRANT USE SCHEMA, SELECT ON SCHEMA system.billing  TO `cost-auditors`;
  GRANT USE SCHEMA, SELECT ON SCHEMA system.compute  TO `cost-auditors`;
  GRANT USE SCHEMA, SELECT ON SCHEMA system.lakeflow TO `cost-auditors`;
  ```

- Databricks Runtime 14.3+ or serverless (the SQL uses named parameter markers).

A check whose tables you can't read is listed under "Checks that couldn't run"; the rest still run.

### Option 1: deploy the bundle (scheduled weekly job)

```bash
databricks bundle validate -t dev
databricks bundle deploy -t dev --var="catalog=main"
databricks bundle run cost_audit -t dev
```

This creates a `cost_audit` schema (prefixed per user in dev), a `reports` volume for the HTML and Markdown
files, a `findings` table, and a weekly job on serverless compute. The `prod` target unpauses the schedule.

Variables: `catalog`, `schema`, `lookback_days`, `discount_rate` (your negotiated discount off list, 0 to 1),
`required_tags`.

### Option 2: run the notebook once

Import the repo as a Git folder, open `notebooks/run_cost_audit.py`, attach it to serverless or any UC cluster,
fill in the widgets and run all. The report renders in the notebook.

### Option 3: from Python

```python
from cost_audit import AuditConfig, run_audit
from cost_audit.report import write_report

result = run_audit(spark, AuditConfig(lookback_days=30, discount_rate=0.2))
write_report(result, "/Volumes/main/cost_audit/reports")
```

### Trying it on a personal or trial workspace

1. Start a Databricks free trial on AWS, Azure or GCP (a full workspace, with Unity Catalog), or use
   Free Edition. **Tested on Free Edition (December 2026):** all eight system tables were readable and every
   check ran. Free Edition is serverless only, so the cluster checks have nothing to look at, and it can't
   deploy the bundle: import `dist/run_cost_audit_standalone.py` as a notebook instead (it embeds the package).
2. As account admin, confirm the `compute` and `lakeflow` system schemas are enabled.
3. Create some spend to find: an all-purpose cluster with auto-termination off that sits idle for an hour,
   and a small job pointed at that cluster.
4. Wait a few hours for billing records to land, then deploy and run the bundle as above.

## How accurate is it?

- **List prices, not your invoice.** System tables carry list prices. Set `discount_rate` to get closer.
- **DBUs only.** For classic compute, cloud VM and storage costs are billed by your cloud provider and aren't in
  the system tables, so real savings on classic compute are usually larger than shown.
- **Jobs on all-purpose clusters** can't be costed exactly; Databricks says so too. The tool shares each
  all-purpose usage record across the job tasks that overlapped it in time.
- **The idle check** uses `system.compute.node_timeline`: classic compute only, 90 days of history,
  CPU as a proxy for load.
- **Cluster checks are not yet tested on a real account.** The checks that look at classic clusters
  (idle, auto-termination, jobs on all-purpose) are tested only
  against synthetic system tables so far. Reports from real accounts with classic compute are welcome.
- **Not covered here:** oversized compute, autoscaling, Photon, cluster startup, failed runs, small files and
  unoptimized tables, model serving, DLT pipelines and storage.

## Development

The SQL runs unchanged on Databricks and on open-source Spark 4, so the tests execute the real queries in a
local Spark session against synthetic system tables with known waste planted in them
([`src/cost_audit/synthetic.py`](src/cost_audit/synthetic.py)). Each check's dollar figure is asserted
against a hand calculation. (That's also why the SQL uses `ROW_NUMBER()` subqueries instead of `QUALIFY`:
open-source Spark doesn't support `QUALIFY`.)

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"          # needs Java 17+ for local Spark
pytest
python scripts/generate_example_report.py   # rebuilds examples/
```

Layout:

```
databricks.yml, resources/       bundle: schema, volume, weekly serverless job
notebooks/run_cost_audit.py      notebook the job runs
src/cost_audit/sql/base/         shared views (priced usage, latest cluster/job/warehouse config, utilization)
src/cost_audit/sql/spend/        spend breakdowns
src/cost_audit/sql/checks/       one file per waste check, standard output columns
src/cost_audit/audit.py          runs everything, builds findings, totals without double counting
src/cost_audit/report.py         Markdown and HTML report
```

Adding a check: write `sql/checks/<id>.sql` returning `check_id, workspace_id, resource_type, resource_id,
resource_name, owner, window_cost, est_savings_window, evidence`, register it in `CHECKS` in `audit.py`, and add
a planted scenario plus a test.

## Sources

Table and column names were checked against the Databricks system table reference in December 2026:
[billing usage](https://docs.databricks.com/aws/en/admin/system-tables/billing),
[pricing](https://docs.databricks.com/aws/en/admin/system-tables/pricing),
[compute](https://docs.databricks.com/aws/en/admin/system-tables/compute),
[warehouses](https://docs.databricks.com/aws/en/admin/system-tables/warehouses),
[jobs](https://docs.databricks.com/aws/en/admin/system-tables/jobs),
[cost monitoring](https://docs.databricks.com/aws/en/admin/usage/system-tables).

## Want the full audit?

This repo finds the most common problems. The full Databricks cost and health audit adds more checks
(right-sizing, autoscaling, Photon, startup overhead and failed runs among them), a client-ready report and a
step-by-step plan to make each fix safely in production. If you'd like that for your account, open an issue
or reach out through my GitHub profile.

## License

Apache License 2.0. It's as permissive as MIT, and it adds an explicit patent grant and contribution terms,
which makes enterprise legal teams more comfortable running and adapting the code.
