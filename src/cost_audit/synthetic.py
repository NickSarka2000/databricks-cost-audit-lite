"""Synthetic copies of the Databricks system tables the audit reads, with known waste planted in them.

Used by the tests and to produce examples/example_report.*. Column names and types follow the
Databricks system table reference (checked December 2026); only the columns the audit needs, plus a few
neighbours, are included. Prices are illustrative, not quotes.

Planted scenarios (14-day window, 2026-11-17 to 2026-11-30):
  A  shared-analytics: all-purpose, 8 fixed workers, auto-termination off, idle stretches,
     and the nightly_sales_etl job running on it every morning.
  B  ds-sandbox: all-purpose, auto-termination 120 min, untagged.
  C  customer_360_build: job clusters with 16 workers at ~25% CPU (oversized).
  D  hourly_ping_ingest: 2-minute job that waits 5 minutes for its cluster every hour.
  E  flaky_reconcile: fails 5 of 14 runs.
  F  pandas_feature_job: Photon on, ~15% CPU.
  G  BI Warehouse: Pro, auto-stop 120 min (plus a retraction and restatement pair).
  H  Serverless Starter: serverless warehouse, auto-stop 10 min, untagged (no waste).
  I  one_off_test: a job that ran once and failed (a one-off, so not a recurring saving).
  J  Account-level usage with no workspace_id (networking), as seen on a real Free Edition account.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal

from pyspark.sql import types as T

ACCOUNT = "acct-0001"
CLOUD = "AWS"
WINDOW_END = dt.date(2026, 12, 1)
LOOKBACK_DAYS = 14
DAYS = [WINDOW_END - dt.timedelta(days=d) for d in range(LOOKBACK_DAYS, 0, -1)]

PRICES = {  # USD per DBU, illustrative
    "PREMIUM_ALL_PURPOSE_COMPUTE": 0.55,
    "PREMIUM_ALL_PURPOSE_COMPUTE_(PHOTON)": 0.55,
    "PREMIUM_JOBS_COMPUTE": 0.15,
    "PREMIUM_JOBS_COMPUTE_(PHOTON)": 0.15,
    "PREMIUM_SQL_PRO_COMPUTE": 0.55,
    "PREMIUM_SERVERLESS_SQL_COMPUTE": 0.70,
}
OLD_ALL_PURPOSE_PRICE = 0.50       # in force until PRICE_CHANGE, to exercise the time-bounded price join
PRICE_CHANGE = dt.datetime(2026, 11, 20)

D = lambda x: Decimal(str(round(x, 10)))  # noqa: E731


def _dec():
    return T.DecimalType(38, 18)


USAGE_SCHEMA = T.StructType([
    T.StructField("record_id", T.StringType()),
    T.StructField("account_id", T.StringType()),
    T.StructField("workspace_id", T.StringType()),
    T.StructField("sku_name", T.StringType()),
    T.StructField("cloud", T.StringType()),
    T.StructField("usage_start_time", T.TimestampType()),
    T.StructField("usage_end_time", T.TimestampType()),
    T.StructField("usage_date", T.DateType()),
    T.StructField("custom_tags", T.MapType(T.StringType(), T.StringType())),
    T.StructField("usage_unit", T.StringType()),
    T.StructField("usage_quantity", _dec()),
    T.StructField("usage_metadata", T.StructType([
        T.StructField(n, T.StringType()) for n in
        ["cluster_id", "job_id", "warehouse_id", "instance_pool_id", "node_type", "job_run_id",
         "notebook_id", "dlt_pipeline_id", "endpoint_name", "endpoint_id", "run_name", "job_name",
         "notebook_path"]])),
    T.StructField("identity_metadata", T.StructType([
        T.StructField(n, T.StringType()) for n in ["run_as", "owned_by", "created_by"]])),
    T.StructField("record_type", T.StringType()),
    T.StructField("ingestion_date", T.DateType()),
    T.StructField("billing_origin_product", T.StringType()),
    T.StructField("product_features", T.StructType([
        T.StructField("jobs_tier", T.StringType()),
        T.StructField("sql_tier", T.StringType()),
        T.StructField("dlt_tier", T.StringType()),
        T.StructField("is_serverless", T.BooleanType()),
        T.StructField("is_photon", T.BooleanType()),
        T.StructField("serving_type", T.StringType()),
        T.StructField("performance_target", T.StringType())])),
    T.StructField("usage_type", T.StringType()),
])

PRICE_SCHEMA = T.StructType([
    T.StructField("price_start_time", T.TimestampType()),
    T.StructField("price_end_time", T.TimestampType()),
    T.StructField("account_id", T.StringType()),
    T.StructField("sku_name", T.StringType()),
    T.StructField("cloud", T.StringType()),
    T.StructField("currency_code", T.StringType()),
    T.StructField("usage_unit", T.StringType()),
    T.StructField("pricing", T.StructType([
        T.StructField("default", _dec()),
        T.StructField("promotional", T.StructType([T.StructField("default", _dec())])),
        T.StructField("effective_list", T.StructType([T.StructField("default", _dec())]))])),
])

CLUSTERS_SCHEMA = T.StructType([
    T.StructField("account_id", T.StringType()),
    T.StructField("workspace_id", T.StringType()),
    T.StructField("cluster_id", T.StringType()),
    T.StructField("cluster_name", T.StringType()),
    T.StructField("owned_by", T.StringType()),
    T.StructField("create_time", T.TimestampType()),
    T.StructField("delete_time", T.TimestampType()),
    T.StructField("driver_node_type", T.StringType()),
    T.StructField("worker_node_type", T.StringType()),
    T.StructField("worker_count", T.LongType()),
    T.StructField("min_autoscale_workers", T.LongType()),
    T.StructField("max_autoscale_workers", T.LongType()),
    T.StructField("auto_termination_minutes", T.LongType()),
    T.StructField("enable_elastic_disk", T.BooleanType()),
    T.StructField("tags", T.MapType(T.StringType(), T.StringType())),
    T.StructField("cluster_source", T.StringType()),
    T.StructField("init_scripts", T.ArrayType(T.StringType())),
    T.StructField("driver_instance_pool_id", T.StringType()),
    T.StructField("worker_instance_pool_id", T.StringType()),
    T.StructField("dbr_version", T.StringType()),
    T.StructField("change_time", T.TimestampType()),
    T.StructField("change_date", T.DateType()),
    T.StructField("data_security_mode", T.StringType()),
    T.StructField("policy_id", T.StringType()),
])

NODE_SEGMENT_SCHEMA = T.StructType([
    T.StructField("workspace_id", T.StringType()),
    T.StructField("cluster_id", T.StringType()),
    T.StructField("seg_start", T.TimestampType()),
    T.StructField("seg_end", T.TimestampType()),
    T.StructField("cpu", T.DoubleType()),
    T.StructField("mem", T.DoubleType()),
    T.StructField("nodes", T.IntegerType()),
    T.StructField("node_type", T.StringType()),
])

WAREHOUSES_SCHEMA = T.StructType([
    T.StructField("warehouse_id", T.StringType()),
    T.StructField("workspace_id", T.StringType()),
    T.StructField("account_id", T.StringType()),
    T.StructField("warehouse_name", T.StringType()),
    T.StructField("warehouse_type", T.StringType()),
    T.StructField("warehouse_channel", T.StringType()),
    T.StructField("warehouse_size", T.StringType()),
    T.StructField("min_clusters", T.IntegerType()),
    T.StructField("max_clusters", T.IntegerType()),
    T.StructField("auto_stop_minutes", T.IntegerType()),
    T.StructField("tags", T.MapType(T.StringType(), T.StringType())),
    T.StructField("change_time", T.TimestampType()),
    T.StructField("delete_time", T.TimestampType()),
])

JOBS_SCHEMA = T.StructType([
    T.StructField("account_id", T.StringType()),
    T.StructField("workspace_id", T.StringType()),
    T.StructField("job_id", T.StringType()),
    T.StructField("name", T.StringType()),
    T.StructField("description", T.StringType()),
    T.StructField("creator_id", T.StringType()),
    T.StructField("tags", T.MapType(T.StringType(), T.StringType())),
    T.StructField("change_time", T.TimestampType()),
    T.StructField("delete_time", T.TimestampType()),
    T.StructField("run_as", T.StringType()),
    T.StructField("paused", T.BooleanType()),
    T.StructField("create_time", T.TimestampType()),
])

JOB_RUN_SCHEMA = T.StructType([
    T.StructField("account_id", T.StringType()),
    T.StructField("workspace_id", T.StringType()),
    T.StructField("job_id", T.StringType()),
    T.StructField("run_id", T.StringType()),
    T.StructField("period_start_time", T.TimestampType()),
    T.StructField("period_end_time", T.TimestampType()),
    T.StructField("trigger_type", T.StringType()),
    T.StructField("run_type", T.StringType()),
    T.StructField("run_name", T.StringType()),
    T.StructField("compute_ids", T.ArrayType(T.StringType())),
    T.StructField("result_state", T.StringType()),
    T.StructField("termination_code", T.StringType()),
    T.StructField("job_parameters", T.MapType(T.StringType(), T.StringType())),
    T.StructField("setup_duration_seconds", T.LongType()),
    T.StructField("queue_duration_seconds", T.LongType()),
    T.StructField("run_duration_seconds", T.LongType()),
    T.StructField("cleanup_duration_seconds", T.LongType()),
    T.StructField("execution_duration_seconds", T.LongType()),
])

TASK_RUN_SCHEMA = T.StructType([
    T.StructField("account_id", T.StringType()),
    T.StructField("workspace_id", T.StringType()),
    T.StructField("job_id", T.StringType()),
    T.StructField("run_id", T.StringType()),
    T.StructField("job_run_id", T.StringType()),
    T.StructField("parent_run_id", T.StringType()),
    T.StructField("period_start_time", T.TimestampType()),
    T.StructField("period_end_time", T.TimestampType()),
    T.StructField("task_key", T.StringType()),
    T.StructField("compute_ids", T.ArrayType(T.StringType())),
    T.StructField("result_state", T.StringType()),
    T.StructField("termination_code", T.StringType()),
    T.StructField("task_parameters", T.MapType(T.StringType(), T.StringType())),
    T.StructField("setup_duration_seconds", T.LongType()),
    T.StructField("cleanup_duration_seconds", T.LongType()),
    T.StructField("execution_duration_seconds", T.LongType()),
])


def _at(day: dt.date, hh: int, mm: int = 0) -> dt.datetime:
    return dt.datetime.combine(day, dt.time()) + dt.timedelta(hours=hh, minutes=mm)


class _Builder:
    def __init__(self):
        self.usage, self.segments, self.clusters, self.jobs = [], [], [], []
        self.job_runs, self.task_runs, self.warehouses = [], [], []
        self._rid = 0

    def rid(self) -> str:
        self._rid += 1
        return f"rec-{self._rid:07d}"

    # -- usage -------------------------------------------------------------------------------------
    def bill(self, ws, start, end, dbu_per_hour, sku, product, tags=None, cluster_id=None, job_id=None,
             job_run_id=None, warehouse_id=None, photon=False, serverless=False, run_as=None,
             record_type="ORIGINAL", quantity_override=None):
        """Split [start, end) at clock hours and emit one usage record per hour slice."""
        t = start
        while t < end:
            hour_start = t.replace(minute=0, second=0, microsecond=0)
            hour_end = hour_start + dt.timedelta(hours=1)
            slice_end = min(end, hour_end)
            qty = quantity_override if quantity_override is not None else \
                dbu_per_hour * (slice_end - t).total_seconds() / 3600
            self.usage.append(dict(
                record_id=self.rid(), account_id=ACCOUNT, workspace_id=ws, sku_name=sku, cloud=CLOUD,
                usage_start_time=hour_start, usage_end_time=hour_end, usage_date=hour_start.date(),
                custom_tags=tags or {}, usage_unit="DBU", usage_quantity=D(qty),
                usage_metadata=dict(cluster_id=cluster_id, job_id=job_id, warehouse_id=warehouse_id,
                                    instance_pool_id=None, node_type=None, job_run_id=job_run_id,
                                    notebook_id=None, dlt_pipeline_id=None, endpoint_name=None,
                                    endpoint_id=None, run_name=None, job_name=None, notebook_path=None),
                identity_metadata=dict(run_as=run_as, owned_by=None, created_by=None),
                record_type=record_type, ingestion_date=hour_start.date(), billing_origin_product=product,
                product_features=dict(jobs_tier="CLASSIC" if product == "JOBS" else None,
                                      sql_tier="PRO" if product == "SQL" else None, dlt_tier=None,
                                      is_serverless=serverless, is_photon=photon, serving_type=None,
                                      performance_target=None),
                usage_type="COMPUTE_TIME"))
            t = slice_end

    def cluster(self, ws, cid, name, owner, source, workers=None, autoscale=None, autoterm=0,
                node="i3.xlarge", tags=None, dbr="16.4.x-scala2.12", created=None):
        created = created or _at(DAYS[0] - dt.timedelta(days=30), 9)
        self.clusters.append(dict(
            account_id=ACCOUNT, workspace_id=ws, cluster_id=cid, cluster_name=name, owned_by=owner,
            create_time=created, delete_time=None, driver_node_type=node, worker_node_type=node,
            worker_count=workers, min_autoscale_workers=autoscale[0] if autoscale else None,
            max_autoscale_workers=autoscale[1] if autoscale else None, auto_termination_minutes=autoterm,
            enable_elastic_disk=True, tags=tags or {}, cluster_source=source, init_scripts=[],
            driver_instance_pool_id=None, worker_instance_pool_id=None, dbr_version=dbr,
            change_time=created, change_date=created.date(), data_security_mode="USER_ISOLATION",
            policy_id=None))

    def seg(self, ws, cid, start, end, cpu, mem, nodes, node="i3.xlarge"):
        self.segments.append(dict(workspace_id=ws, cluster_id=cid, seg_start=start, seg_end=end,
                                  cpu=float(cpu), mem=float(mem), nodes=nodes, node_type=node))

    def job(self, ws, job_id, name, run_as, tags=None):
        t = _at(DAYS[0] - dt.timedelta(days=60), 9)
        self.jobs.append(dict(account_id=ACCOUNT, workspace_id=ws, job_id=job_id, name=name,
                              description=None, creator_id="u-1", tags=tags or {}, change_time=t,
                              delete_time=None, run_as=run_as, paused=False, create_time=t))

    def job_run(self, ws, job_id, run_id, start, end, compute_ids, state="SUCCEEDED",
                setup_s=None, exec_s=None, cleanup_s=0):
        self.job_runs.append(dict(
            account_id=ACCOUNT, workspace_id=ws, job_id=job_id, run_id=run_id, period_start_time=start,
            period_end_time=end, trigger_type="CRON", run_type="JOB_RUN", run_name=None,
            compute_ids=compute_ids, result_state=state, termination_code=None, job_parameters={},
            setup_duration_seconds=setup_s, queue_duration_seconds=0,
            run_duration_seconds=int((end - start).total_seconds()), cleanup_duration_seconds=cleanup_s,
            execution_duration_seconds=exec_s))
        self.task_runs.append(dict(
            account_id=ACCOUNT, workspace_id=ws, job_id=job_id, run_id=f"{run_id}-t1", job_run_id=run_id,
            parent_run_id=run_id, period_start_time=start, period_end_time=end, task_key="main",
            compute_ids=compute_ids, result_state=state, termination_code=None, task_parameters={},
            setup_duration_seconds=setup_s, cleanup_duration_seconds=cleanup_s,
            execution_duration_seconds=exec_s))


def build() -> _Builder:
    b = _Builder()
    ap = "PREMIUM_ALL_PURPOSE_COMPUTE"

    # A: shared-analytics, 8 fixed workers + driver = 9 DBU/h, auto-termination off.
    b.cluster("2222", "0101-shared-analytics", "shared-analytics", "alice@example.com", "UI",
              workers=8, autoterm=0, tags={"team": "analytics"})
    b.job("2222", "9001", "nightly_sales_etl", "alice@example.com", {"team": "analytics"})
    for day in DAYS:
        cid = "0101-shared-analytics"
        sku_price_tags = {"team": "analytics"}
        b.bill("2222", _at(day, 7), _at(day, 19), 9, ap, "ALL_PURPOSE", sku_price_tags, cluster_id=cid)
        b.seg("2222", cid, _at(day, 7), _at(day, 8), 60, 55, 9)    # nightly_sales_etl
        b.seg("2222", cid, _at(day, 8), _at(day, 9), 2, 20, 9)     # idle
        b.seg("2222", cid, _at(day, 9), _at(day, 12), 45, 50, 9)   # analysts
        b.seg("2222", cid, _at(day, 12), _at(day, 13), 2, 20, 9)   # lunch, idle
        b.seg("2222", cid, _at(day, 13), _at(day, 16), 20, 35, 9)  # light afternoon load
        b.seg("2222", cid, _at(day, 16), _at(day, 19), 2, 20, 9)   # left on until someone stops it
        b.job_run("2222", "9001", f"r9001-{day:%m%d}", _at(day, 7), _at(day, 8), [cid],
                  setup_s=0, exec_s=3600)

    # B: ds-sandbox, autoscale 1-4 (2 workers in practice) = 3 DBU/h, auto-termination 120, untagged.
    b.cluster("2222", "0102-ds-sandbox", "ds-sandbox", "bob@example.com", "UI",
              autoscale=(1, 4), autoterm=120)
    for day in DAYS:
        if day.weekday() >= 5:
            continue
        cid = "0102-ds-sandbox"
        b.bill("2222", _at(day, 10), _at(day, 13, 30), 3, ap, "ALL_PURPOSE", {}, cluster_id=cid)
        b.seg("2222", cid, _at(day, 10), _at(day, 11, 30), 35, 45, 3)
        b.seg("2222", cid, _at(day, 11, 30), _at(day, 13, 30), 1, 15, 3)

    # C: customer_360_build, new job cluster per run, 16 x r5.2xlarge workers (2 DBU/node/h) = 34 DBU/h.
    b.job("1111", "9002", "customer_360_build", "svc-etl@example.com", {"team": "data-eng"})
    for day in DAYS:
        cid = f"jc-9002-{day:%m%d}"
        b.cluster("1111", cid, f"job-9002-run-{day:%m%d}", "svc-etl@example.com", "JOB",
                  workers=16, autoterm=0, node="r5.2xlarge", tags={"team": "data-eng"},
                  created=_at(day, 2))
        b.bill("1111", _at(day, 2), _at(day, 4), 34, "PREMIUM_JOBS_COMPUTE", "JOBS", {"team": "data-eng"},
               cluster_id=cid, job_id="9002", job_run_id=f"r9002-{day:%m%d}", run_as="svc-etl@example.com")
        b.seg("1111", cid, _at(day, 2), _at(day, 3), 22, 28, 17, "r5.2xlarge")
        b.seg("1111", cid, _at(day, 3), _at(day, 4), 26, 30, 17, "r5.2xlarge")
        b.job_run("1111", "9002", f"r9002-{day:%m%d}", _at(day, 2), _at(day, 4), [cid],
                  setup_s=300, exec_s=6900)

    # D: hourly_ping_ingest: 5 min startup + 2 min work, every hour, 2 DBU/h; 5 of 7 minutes billed.
    b.job("1111", "9003", "hourly_ping_ingest", "svc-etl@example.com", {"team": "data-eng"})
    for day in DAYS:
        for h in range(24):
            cid = f"jc-9003-{day:%m%d}-{h:02d}"
            run_id = f"r9003-{day:%m%d}-{h:02d}"
            b.cluster("1111", cid, f"job-9003-{run_id}", "svc-etl@example.com", "JOB",
                      workers=1, node="m5.large", tags={"team": "data-eng"}, created=_at(day, h))
            b.bill("1111", _at(day, h, 2), _at(day, h, 7), 2, "PREMIUM_JOBS_COMPUTE", "JOBS",
                   {"team": "data-eng"}, cluster_id=cid, job_id="9003", job_run_id=run_id)
            b.seg("1111", cid, _at(day, h, 5), _at(day, h, 7), 50, 40, 2, "m5.large")
            b.job_run("1111", "9003", run_id, _at(day, h), _at(day, h, 7), [cid], setup_s=300, exec_s=120)

    # E: flaky_reconcile, 5 nodes = 5 DBU/h, 45 min a day, fails on 5 of 14 days.
    b.job("1111", "9004", "flaky_reconcile", "carol@example.com", {"team": "finance"})
    for i, day in enumerate(DAYS):
        cid = f"jc-9004-{day:%m%d}"
        run_id = f"r9004-{day:%m%d}"
        state = "FAILED" if i % 3 == 0 else "SUCCEEDED"   # days 0,3,6,9,12 -> 5 failures
        b.cluster("1111", cid, f"job-9004-{run_id}", "carol@example.com", "JOB", workers=4,
                  tags={"team": "finance"}, created=_at(day, 5))
        b.bill("1111", _at(day, 5), _at(day, 5, 45), 5, "PREMIUM_JOBS_COMPUTE", "JOBS", {"team": "finance"},
               cluster_id=cid, job_id="9004", job_run_id=run_id)
        b.seg("1111", cid, _at(day, 5), _at(day, 5, 45), 55, 60, 5)
        b.job_run("1111", "9004", run_id, _at(day, 5), _at(day, 5, 45), [cid], state=state,
                  setup_s=240, exec_s=2460)

    # F: pandas_feature_job, Photon, 6 nodes x 1 DBU x 2 (Photon multiplier) = 12 DBU/h, 90 min/day.
    b.job("1111", "9005", "pandas_feature_job", "dave@example.com", {"team": "ml"})
    for day in DAYS:
        cid = f"jc-9005-{day:%m%d}"
        run_id = f"r9005-{day:%m%d}"
        b.cluster("1111", cid, f"job-9005-{run_id}", "dave@example.com", "JOB", workers=5,
                  tags={"team": "ml"}, dbr="16.4.x-photon-scala2.12", created=_at(day, 3))
        b.bill("1111", _at(day, 3), _at(day, 4, 30), 12, "PREMIUM_JOBS_COMPUTE_(PHOTON)", "JOBS",
               {"team": "ml"}, cluster_id=cid, job_id="9005", job_run_id=run_id, photon=True)
        b.seg("1111", cid, _at(day, 3), _at(day, 4, 30), 15, 65, 6)
        b.job_run("1111", "9005", run_id, _at(day, 3), _at(day, 4, 30), [cid], setup_s=240, exec_s=5160)

    # G: BI Warehouse, Pro Medium (24 DBU/h), auto-stop 120, weekdays 08:00-18:00.
    b.warehouses.append(dict(warehouse_id="wh-bi", workspace_id="2222", account_id=ACCOUNT,
                             warehouse_name="BI Warehouse", warehouse_type="PRO", warehouse_channel="CURRENT",
                             warehouse_size="MEDIUM", min_clusters=1, max_clusters=2, auto_stop_minutes=120,
                             tags={"team": "analytics"}, change_time=_at(DAYS[0] - dt.timedelta(days=90), 9),
                             delete_time=None))
    for day in DAYS:
        if day.weekday() >= 5:
            continue
        b.bill("2222", _at(day, 8), _at(day, 18), 24, "PREMIUM_SQL_PRO_COMPUTE", "SQL", {"team": "analytics"},
               warehouse_id="wh-bi")
    # A billing correction: one extra hour billed on the first Monday, then retracted and restated
    # at 20 DBU. Net effect should be +20 DBU.
    monday = next(d for d in DAYS if d.weekday() == 0)
    for rtype, qty in (("ORIGINAL", 24), ("RETRACTION", -24), ("RESTATEMENT", 20)):
        b.bill("2222", _at(monday, 18), _at(monday, 19), 0, "PREMIUM_SQL_PRO_COMPUTE", "SQL",
               {"team": "analytics"}, warehouse_id="wh-bi", record_type=rtype, quantity_override=qty)

    # H: Serverless Starter, Small (12 DBU/h), auto-stop 10, 2 h/day, untagged. Should raise nothing but tags.
    b.warehouses.append(dict(warehouse_id="wh-sls", workspace_id="2222", account_id=ACCOUNT,
                             warehouse_name="Serverless Starter", warehouse_type="SERVERLESS",
                             warehouse_channel="CURRENT", warehouse_size="SMALL", min_clusters=1, max_clusters=1,
                             auto_stop_minutes=10, tags={}, change_time=_at(DAYS[0] - dt.timedelta(days=90), 9),
                             delete_time=None))
    for day in DAYS:
        b.bill("2222", _at(day, 14), _at(day, 16), 12, "PREMIUM_SERVERLESS_SQL_COMPUTE", "SQL", {},
               warehouse_id="wh-sls", serverless=True)

    # I: one_off_test, ran once and failed. Should not be flagged as failed_job_runs.
    b.job("1111", "9006", "one_off_test", "erin@example.com", {"team": "ml"})
    day = DAYS[2]
    b.cluster("1111", "jc-9006", "job-9006-r9006", "erin@example.com", "JOB", workers=1,
              tags={"team": "ml"}, created=_at(day, 11))
    b.bill("1111", _at(day, 11), _at(day, 11, 30), 2, "PREMIUM_JOBS_COMPUTE", "JOBS", {"team": "ml"},
           cluster_id="jc-9006", job_id="9006", job_run_id="r9006")
    b.job_run("1111", "9006", "r9006", _at(day, 11), _at(day, 11, 30), ["jc-9006"], state="FAILED",
              setup_s=120, exec_s=1680)

    # J: account-level usage with no workspace (e.g. networking), untagged.
    b.bill(None, _at(DAYS[1], 0), _at(DAYS[1], 1), 1, "PREMIUM_JOBS_COMPUTE", "NETWORKING")
    return b


def _price_rows():
    rows = []
    start = dt.datetime(2024, 1, 1)
    for sku, price in PRICES.items():
        if "ALL_PURPOSE" in sku:
            rows.append((start, PRICE_CHANGE, sku, OLD_ALL_PURPOSE_PRICE))
            rows.append((PRICE_CHANGE, None, sku, price))
        else:
            rows.append((start, None, sku, price))
    return [dict(price_start_time=s, price_end_time=e, account_id=ACCOUNT, sku_name=sku, cloud=CLOUD,
                 currency_code="USD", usage_unit="DBU",
                 pricing=dict(default=D(p), promotional=dict(default=D(p)), effective_list=dict(default=D(p))))
            for s, e, sku, p in rows]


def create_tables(spark, catalog: str = "spark_catalog") -> None:
    """Write the synthetic system tables as <catalog>.billing.*, <catalog>.compute.*, <catalog>.lakeflow.*"""
    b = build()
    for schema in ("billing", "compute", "lakeflow"):
        spark.sql(f"CREATE DATABASE IF NOT EXISTS {catalog}.{schema}")

    def save(rows, schema, name):
        spark.createDataFrame(rows, schema).write.mode("overwrite").saveAsTable(f"{catalog}.{name}")

    save(b.usage, USAGE_SCHEMA, "billing.usage")
    save(_price_rows(), PRICE_SCHEMA, "billing.list_prices")
    save(b.clusters, CLUSTERS_SCHEMA, "compute.clusters")
    save(b.warehouses, WAREHOUSES_SCHEMA, "compute.warehouses")
    save(b.jobs, JOBS_SCHEMA, "lakeflow.jobs")
    save(b.job_runs, JOB_RUN_SCHEMA, "lakeflow.job_run_timeline")
    save(b.task_runs, TASK_RUN_SCHEMA, "lakeflow.job_task_run_timeline")

    # node_timeline: one row per node per minute, expanded from the segments inside Spark.
    spark.createDataFrame(b.segments, NODE_SEGMENT_SCHEMA).createOrReplaceTempView("_ca_segments")
    spark.sql(f"""
        SELECT '{ACCOUNT}' AS account_id, workspace_id, cluster_id,
               concat(cluster_id, '-n', CAST(n AS STRING)) AS instance_id,
               m AS start_time, m + INTERVAL 1 MINUTE AS end_time, n = 0 AS driver,
               cpu * 0.8 AS cpu_user_percent, cpu * 0.2 AS cpu_system_percent, 0.5D AS cpu_wait_percent,
               mem AS mem_used_percent, 0.0D AS mem_swap_percent,
               CAST(0 AS BIGINT) AS network_sent_bytes, CAST(0 AS BIGINT) AS network_received_bytes,
               CAST(NULL AS MAP<STRING, BIGINT>) AS disk_free_bytes_per_mount_point,
               node_type, CAST(NULL AS STRING) AS private_ip
        FROM _ca_segments
        LATERAL VIEW explode(sequence(seg_start, seg_end - INTERVAL 1 MINUTE, INTERVAL 1 MINUTE)) t AS m
        LATERAL VIEW explode(sequence(0, nodes - 1)) u AS n
    """).write.mode("overwrite").saveAsTable(f"{catalog}.compute.node_timeline")
