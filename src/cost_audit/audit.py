"""Runs the spend queries and waste checks against Databricks system tables.

Works anywhere there is a SparkSession that can read the system tables: a Databricks notebook or job,
Databricks Connect, or a local Spark session pointed at synthetic copies (see tests/).
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .config import AuditConfig

SQL_DIR = Path(__file__).parent / "sql"

# Order matters: later views read earlier ones.
BASE_VIEWS = [
    "ca_usage_priced",
    "ca_prices_current",
    "ca_clusters_latest",
    "ca_jobs_latest",
    "ca_warehouses_latest",
    "ca_cluster_minutes",
    "ca_cluster_resource",
    "ca_cluster_stats",
]

SPEND_QUERIES = ["by_product", "by_workspace", "by_job", "by_cluster", "by_warehouse", "by_tag", "daily"]

# kind: savings = has a dollar saving; config = setting to change, dollars counted elsewhere;
#       visibility = no saving, but blocks cost ownership.
# group: findings on the same resource in the same group overlap, so only the largest counts toward totals.
CHECKS = {
    "jobs_on_all_purpose": dict(
        title="Scheduled job running on all-purpose compute",
        kind="savings", group="pricing", confidence="high",
        fix="Point the job at a job cluster (or serverless jobs compute) instead of the shared "
            "all-purpose cluster. Same code, cheaper DBU rate."),
    "idle_all_purpose": dict(
        title="All-purpose cluster running while idle",
        kind="savings", group="idle", confidence="medium",
        fix="Set auto-termination to 20 minutes or less, and enforce it with a cluster policy."),
    "warehouse_auto_stop": dict(
        title="SQL warehouse slow to auto-stop",
        kind="savings", group="idle", confidence="medium",
        fix="Lower auto-stop to 10 minutes (5 for serverless), or move the warehouse to serverless."),
    "autotermination_config": dict(
        title="Auto-termination off or set too long",
        kind="config", group="config", confidence="high",
        fix="Set auto-termination to 20 minutes or less; enforce with a cluster policy."),
    "untagged_spend": dict(
        title="Spend without required tags",
        kind="visibility", group="visibility", confidence="high",
        fix="Require tags through cluster policies, budget policies and job templates."),
}

DAYS_PER_MONTH = 30.4


@dataclass
class Finding:
    check_id: str
    title: str
    kind: str
    group: str
    confidence: str
    fix: str
    workspace_id: str
    resource_type: str
    resource_id: str
    resource_name: str
    owner: str | None
    window_cost: float
    est_savings_window: float | None
    est_savings_monthly: float | None
    evidence: str


@dataclass
class AuditResult:
    config: AuditConfig
    generated_at: dt.datetime
    window_start: dt.date
    window_end: dt.date
    total_cost: float
    unpriced_usage_rows: int
    spend: dict = field(default_factory=dict)
    findings: list = field(default_factory=list)
    skipped: dict = field(default_factory=dict)

    @property
    def monthly_factor(self) -> float:
        return DAYS_PER_MONTH / max(1, (self.window_end - self.window_start).days)

    @property
    def monthly_spend(self) -> float:
        return self.total_cost * self.monthly_factor

    def savings_findings(self) -> list:
        f = [x for x in self.findings if x.kind == "savings" and (x.est_savings_monthly or 0) > 0]
        return sorted(f, key=lambda x: x.est_savings_monthly, reverse=True)

    def top_findings(self) -> list:
        return self.savings_findings()[: self.config.top_n]

    def combined_monthly_savings(self) -> float:
        """Total that avoids double counting: per resource, take the largest finding in each overlap
        group, add across groups, and cap at that resource's spend."""
        by_res: dict = {}
        for f in self.savings_findings():
            key = (f.workspace_id, f.resource_type, f.resource_id)
            r = by_res.setdefault(key, {"groups": {}, "cost": 0.0})
            r["groups"][f.group] = max(r["groups"].get(f.group, 0.0), f.est_savings_window or 0.0)
            r["cost"] = max(r["cost"], f.window_cost or 0.0)
        total = sum(min(sum(r["groups"].values()), r["cost"]) for r in by_res.values())
        return total * self.monthly_factor

    def findings_as_dicts(self) -> list:
        return [asdict(f) for f in self.findings]


_MARKER = re.compile(r"(?<![:\w]):([A-Za-z_]\w*)")


def load_sql(relpath: str, config: AuditConfig) -> tuple[str, dict]:
    """Read a SQL file, fill in the (validated) catalog name, and return only the parameters it uses."""
    text = (SQL_DIR / relpath).read_text().replace("{catalog}", config.catalog)
    params = config.sql_params()
    used = {name: params[name] for name in _MARKER.findall(text) if name in params}
    return text, used


def _run(spark, relpath: str, config: AuditConfig):
    text, args = load_sql(relpath, config)
    return spark.sql(text, args=args) if args else spark.sql(text)


def _rows(df) -> list:
    return [r.asDict(recursive=True) for r in df.collect()]


def _short_error(exc: Exception) -> str:
    lines = [ln.strip() for ln in str(exc).strip().splitlines() if ln.strip()]
    # Py4J errors open with a generic line; the useful one names the exception or error class.
    for ln in lines:
        if re.search(r"\[[A-Z_]+\]|Exception:", ln):
            return ln[:300]
    return lines[0][:300] if lines else type(exc).__name__


def _try_cache(df):
    """Cache where the compute allows it. Serverless and standard-access compute refuse PERSIST,
    so fall back to recomputing; results are the same, just slower."""
    try:
        return df.cache()
    except Exception:  # noqa: BLE001
        return df


def build_base_views(spark, config: AuditConfig) -> dict:
    """Create the session-scoped temp views every query reads. Returns {view: error} for views that
    couldn't be built (for example a system schema that isn't enabled)."""
    failed = {}
    for view in BASE_VIEWS:
        try:
            df = _run(spark, f"base/{view}.sql", config)
            if view in ("ca_usage_priced", "ca_cluster_minutes"):
                df = _try_cache(df)
            df.createOrReplaceTempView(view)
        except Exception as exc:  # noqa: BLE001 - surface any failure as a skipped dependency
            if view == "ca_usage_priced":
                raise RuntimeError(
                    "Couldn't read system.billing.usage / list_prices. Check that the billing system "
                    f"schema is enabled and you have SELECT on it. Spark said: {_short_error(exc)}") from exc
            failed[view] = _short_error(exc)
    return failed


def run_audit(spark, config: AuditConfig | None = None) -> AuditResult:
    config = config or AuditConfig()
    failed_views = build_base_views(spark, config)

    totals = spark.sql(
        "SELECT COALESCE(SUM(cost), 0) AS cost, "
        "SUM(CASE WHEN unit_list_price IS NULL THEN 1 ELSE 0 END) AS unpriced FROM ca_usage_priced"
    ).collect()[0]

    result = AuditResult(
        config=config,
        generated_at=dt.datetime.now(dt.timezone.utc).replace(microsecond=0),
        window_start=config.window_start,
        window_end=config.window_end,
        total_cost=float(totals["cost"] or 0.0),
        unpriced_usage_rows=int(totals["unpriced"] or 0),
    )
    for view, err in failed_views.items():
        result.skipped[f"view:{view}"] = err

    for name in SPEND_QUERIES:
        try:
            result.spend[name] = _rows(_run(spark, f"spend/{name}.sql", config))
        except Exception as exc:  # noqa: BLE001
            result.skipped[f"spend:{name}"] = _short_error(exc)

    factor = result.monthly_factor
    for check_id, meta in CHECKS.items():
        try:
            rows = _rows(_run(spark, f"checks/{check_id}.sql", config))
        except Exception as exc:  # noqa: BLE001
            result.skipped[check_id] = _short_error(exc)
            continue
        for r in rows:
            sav = r.get("est_savings_window")
            sav = None if sav is None else max(0.0, float(sav))
            result.findings.append(Finding(
                check_id=check_id, title=meta["title"], kind=meta["kind"], group=meta["group"],
                confidence=meta["confidence"], fix=meta["fix"],
                workspace_id=str(r["workspace_id"] or "account"), resource_type=r["resource_type"],
                resource_id=str(r["resource_id"]), resource_name=r["resource_name"] or str(r["resource_id"]),
                owner=r.get("owner"), window_cost=float(r["window_cost"] or 0.0),
                est_savings_window=sav,
                est_savings_monthly=None if sav is None else sav * factor,
                evidence=r["evidence"] or "",
            ))
    return result


def save_findings_table(spark, result: AuditResult, table: str) -> None:
    """Append this run's findings to a Delta table, for tracking savings over time."""
    if not re.match(r"^[A-Za-z_]\w*\.[A-Za-z_]\w*\.[A-Za-z_]\w*$", table):
        raise ValueError("table must be catalog.schema.table")
    from pyspark.sql import types as T

    schema = T.StructType(
        [T.StructField(n, T.StringType()) for n in
         ("check_id", "title", "kind", "group", "confidence", "fix", "workspace_id", "resource_type",
          "resource_id", "resource_name", "owner")]
        + [T.StructField(n, T.DoubleType()) for n in ("window_cost", "est_savings_window", "est_savings_monthly")]
        + [T.StructField("evidence", T.StringType()), T.StructField("run_at", T.TimestampType()),
           T.StructField("window_start", T.DateType()), T.StructField("window_end", T.DateType())])
    rows = [
        tuple(f.get(fld.name) for fld in schema.fields[:-3])
        + (result.generated_at.replace(tzinfo=None), result.window_start, result.window_end)
        for f in result.findings_as_dicts()
    ]
    if not rows:
        return
    spark.createDataFrame(rows, schema).write.mode("append").option("mergeSchema", "true").saveAsTable(table)
