# Databricks cost audit

**Window:** 2026-11-17 to 2026-12-01 (end exclusive)  
**Generated:** 2026-12-12 05:58 UTC

- Spend in window: **$2,635** (about $5,722 a month)
- Estimated recoverable: **$1,280 a month** (22% of spend)
- Findings with a dollar saving: 4

## Top 4 savings

| # | Finding | Resource | Workspace | Monthly saving | Confidence | Evidence | Fix |
|---|---|---|---|---|---|---|---|
| 1 | All-purpose cluster running while idle | shared-analytics (cluster) | 2222 | $590 | medium | Idle 4200 of 10080 running minutes; longest idle stretch 180 min; auto-termination is off. | Set auto-termination to 20 minutes or less, and enforce it with a cluster policy. |
| 2 | SQL warehouse slow to auto-stop | BI Warehouse (warehouse) | 2222 | $525 | medium | PRO MEDIUM warehouse; auto-stop 120 min; billed on 10 days. | Lower auto-stop to 10 minutes (5 for serverless), or move the warehouse to serverless. |
| 3 | Scheduled job running on all-purpose compute | nightly_sales_etl (job) | 2222 | $107 | high | Runs on all-purpose cluster shared-analytics. Jobs compute lists at 27% of the all-purpose DBU price. | Point the job at a job cluster (or serverless jobs compute) instead of the shared all-purpose cluster. Same code, cheaper DBU rate. |
| 4 | All-purpose cluster running while idle | ds-sandbox (cluster) | 2222 | $58.09 | medium | Idle 1200 of 2100 running minutes; longest idle stretch 120 min; auto-termination is 120 min. | Set auto-termination to 20 minutes or less, and enforce it with a cluster policy. |

## Settings to change

| Finding | Resource | Workspace | Spend in window | Evidence | Fix |
|---|---|---|---|---|---|
| Auto-termination off or set too long | shared-analytics | 2222 | $815 | Auto-termination is off. | Set auto-termination to 20 minutes or less; enforce with a cluster policy. |
| Auto-termination off or set too long | ds-sandbox | 2222 | $56.17 | Auto-termination is 120 minutes. | Set auto-termination to 20 minutes or less; enforce with a cluster policy. |

## Spend nobody owns

| Resource | Untagged spend in window | Evidence | Fix |
|---|---|---|---|
| Workspace 2222 | $291 | 12% of this spend lacks tag(s): team. | Require tags through cluster policies, budget policies and job templates. |
| Account-level usage (no workspace) | $0.15 | 100% of this spend lacks tag(s): team. | Require tags through cluster policies, budget policies and job templates. |

## Where the money goes

### Spend by product and SKU

| Product | SKU | Cost |
|---|---|---|
| SQL | PREMIUM_SQL_PRO_COMPUTE | $1,331 |
| ALL_PURPOSE | PREMIUM_ALL_PURPOSE_COMPUTE | $872 |
| SQL | PREMIUM_SERVERLESS_SQL_COMPUTE | $235 |
| JOBS | PREMIUM_JOBS_COMPUTE | $159 |
| JOBS | PREMIUM_JOBS_COMPUTE_(PHOTON) | $37.80 |
| NETWORKING | PREMIUM_JOBS_COMPUTE | $0.15 |

### Most expensive jobs

| Job | Workspace | Runs | Cost |
|---|---|---|---|
| customer_360_build | 1111 | 14 | $143 |
| pandas_feature_job | 1111 | 14 | $37.80 |
| hourly_ping_ingest | 1111 | 336 | $8.40 |
| flaky_reconcile | 1111 | 14 | $7.88 |
| one_off_test | 1111 | 1 | $0.15 |

### Most expensive compute (job clusters rolled up to their job)

| Compute | Source | Owner | Clusters | Cost |
|---|---|---|---|---|
| shared-analytics | UI | alice@example.com | 1 | $815 |
| customer_360_build | JOB | svc-etl@example.com | 14 | $143 |
| ds-sandbox | UI | bob@example.com | 1 | $56.17 |
| pandas_feature_job | JOB | dave@example.com | 14 | $37.80 |
| hourly_ping_ingest | JOB | svc-etl@example.com | 336 | $8.40 |
| flaky_reconcile | JOB | carol@example.com | 14 | $7.88 |
| one_off_test | JOB | erin@example.com | 1 | $0.15 |

### SQL warehouses

| Warehouse | Type | Size | Auto-stop (min) | Cost |
|---|---|---|---|---|
| BI Warehouse | PRO | MEDIUM | 120 | $1,331 |
| Serverless Starter | SERVERLESS | SMALL | 10 | $235 |

### Spend by tag

| Tag value | Cost |
|---|---|
| analytics | $2,146 |
| (untagged) | $292 |
| data-eng | $151 |
| ml | $37.95 |
| finance | $7.88 |

## Method and assumptions

- Costs are list prices from system.billing.list_prices (USD). They cover Databricks DBUs only; cloud VM and storage costs for classic compute are extra.
- Monthly figures scale the window to 30.4 days.
- An idle minute is one where cluster-average CPU is under 5%. Idle savings count idle time past 20 minutes in each idle stretch.
- Warehouse savings assume one idle tail per active day, cut to 10 minutes.
- The total avoids double counting: on each resource it keeps only the largest of overlapping findings and caps the saving at that resource's spend.

Checks run: jobs_on_all_purpose, idle_all_purpose, warehouse_auto_stop, autotermination_config, untagged_spend.
