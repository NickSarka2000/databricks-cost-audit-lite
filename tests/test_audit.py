"""End-to-end tests: the exact SQL that runs on Databricks, executed in local Spark against synthetic
system tables with known waste planted in them (see cost_audit/synthetic.py)."""

import datetime as dt

import pytest

from cost_audit import AuditConfig, audit, run_audit, synthetic

AP_HOURS_PER_DAY = 12          # shared-analytics runs 07:00-19:00
DAYS_OLD_PRICE = 3             # Nov 17-19 billed at the old all-purpose price


def find(result, check_id, name):
    hits = [f for f in result.findings if f.check_id == check_id and f.resource_name == name]
    assert len(hits) == 1, f"expected one {check_id} finding for {name}, got {hits}"
    return hits[0]


def names(result, check_id):
    return {f.resource_name for f in result.findings if f.check_id == check_id}


def test_no_check_skipped(result):
    assert result.skipped == {}


def test_total_cost_matches_independent_calculation(result):
    b = synthetic.build()
    prices = synthetic._price_rows()

    def price(sku, t):
        for p in prices:
            if p["sku_name"] == sku and p["price_start_time"] <= t and (
                    p["price_end_time"] is None or t < p["price_end_time"]):
                return float(p["pricing"]["effective_list"]["default"])
        raise AssertionError(sku)

    expected = sum(float(u["usage_quantity"]) * price(u["sku_name"], u["usage_start_time"]) for u in b.usage)
    assert result.total_cost == pytest.approx(expected, rel=1e-9)
    assert result.unpriced_usage_rows == 0


def test_price_change_mid_window_is_respected(result):
    row = next(r for r in result.spend["by_cluster"] if r["resource_name"] == "shared-analytics")
    expected = 9 * AP_HOURS_PER_DAY * (DAYS_OLD_PRICE * 0.50 + (14 - DAYS_OLD_PRICE) * 0.55)
    assert row["cost"] == pytest.approx(expected)


def test_retraction_and_restatement_net_out(result):
    sql_pro = next(r for r in result.spend["by_product"] if r["sku_name"] == "PREMIUM_SQL_PRO_COMPUTE")
    weekdays = sum(1 for d in synthetic.DAYS if d.weekday() < 5)
    assert sql_pro["usage_quantity"] == pytest.approx(24 * 10 * weekdays + 20)


def test_jobs_on_all_purpose(result):
    f = find(result, "jobs_on_all_purpose", "nightly_sales_etl")
    cost = 9 * (DAYS_OLD_PRICE * 0.50 + 11 * 0.55)
    assert f.window_cost == pytest.approx(cost)
    assert f.est_savings_window == pytest.approx(cost * (1 - 0.15 / 0.55))
    assert names(result, "jobs_on_all_purpose") == {"nightly_sales_etl"}


def test_idle_all_purpose(result):
    f = find(result, "idle_all_purpose", "shared-analytics")
    # idle stretches of 60, 60 and 180 minutes a day; 20 minutes of each is allowed
    recoverable_share = (40 + 40 + 160) / (AP_HOURS_PER_DAY * 60)
    assert f.est_savings_window == pytest.approx(f.window_cost * recoverable_share)
    sandbox = find(result, "idle_all_purpose", "ds-sandbox")
    assert sandbox.est_savings_window == pytest.approx(sandbox.window_cost * 100 / 210)


def test_autotermination_config(result):
    assert names(result, "autotermination_config") == {"shared-analytics", "ds-sandbox"}


def test_warehouse_auto_stop(result):
    f = find(result, "warehouse_auto_stop", "BI Warehouse")
    weekdays = sum(1 for d in synthetic.DAYS if d.weekday() < 5)
    billed_hours = 10 * weekdays + 1            # plus the corrected 18:00 hour
    assert f.est_savings_window == pytest.approx(f.window_cost / billed_hours * weekdays * 110 / 60)
    assert "Serverless Starter" not in names(result, "warehouse_auto_stop")


def test_untagged_spend(result):
    f = find(result, "untagged_spend", "Workspace 2222")
    sandbox = 3 * 3.5 * sum(1 for d in synthetic.DAYS if d.weekday() < 5)
    sandbox_cost = sum(3 * 3.5 * (0.50 if d < dt.date(2026, 11, 20) else 0.55)
                       for d in synthetic.DAYS if d.weekday() < 5)
    assert sandbox > 0
    assert f.window_cost == pytest.approx(sandbox_cost + 12 * 2 * 14 * 0.70)
    assert names(result, "untagged_spend") == {"Workspace 2222", "Account-level usage (no workspace)"}


def test_usage_with_no_workspace_is_labelled(result):
    f = find(result, "untagged_spend", "Account-level usage (no workspace)")
    assert f.workspace_id == "account"
    assert f.resource_id == "account"
    assert f.window_cost == pytest.approx(1 * 0.15)


def test_top_findings_sorted_and_limited(result):
    top = result.top_findings()
    assert len(top) <= result.config.top_n
    vals = [f.est_savings_monthly for f in top]
    assert vals == sorted(vals, reverse=True)
    assert all(f.kind == "savings" for f in top)


def test_combined_savings_does_not_double_count(result):
    combined = result.combined_monthly_savings()
    naive = sum(f.est_savings_monthly for f in result.savings_findings())
    assert 0 < combined <= naive
    assert combined < result.monthly_spend


def test_missing_system_schema_skips_checks_instead_of_failing(spark, config, monkeypatch):
    real = audit.load_sql

    def no_lakeflow(relpath, cfg):
        text, args = real(relpath, cfg)
        return text.replace(".lakeflow.", ".lakeflow_not_enabled."), args

    monkeypatch.setattr(audit, "load_sql", no_lakeflow)
    r = run_audit(spark, config)
    for check in ("jobs_on_all_purpose",):
        assert check in r.skipped
    assert "view:ca_jobs_latest" in r.skipped
    assert r.total_cost > 0
    assert any(f.check_id == "warehouse_auto_stop" for f in r.findings)
    monkeypatch.setattr(audit, "load_sql", real)
    # rebuild views for any later test in the session
    audit.build_base_views(spark, config)


def test_window_dates(config):
    assert config.window_start == dt.date(2026, 11, 17)
    assert config.sql_params()["end_date"] == "2026-12-01"


def test_save_findings_table(spark, result):
    audit.save_findings_table(spark, result, "spark_catalog.default.cost_audit_findings")
    audit.save_findings_table(spark, result, "spark_catalog.default.cost_audit_findings")
    n = spark.table("spark_catalog.default.cost_audit_findings").count()
    assert n == 2 * len(result.findings)
    with pytest.raises(ValueError):
        audit.save_findings_table(spark, result, "not a table")
