"""Checks that need no Spark: config validation and that every SQL file only uses known parameters."""

import re

import pytest

from cost_audit import AuditConfig, audit
from cost_audit.audit import _MARKER, BASE_VIEWS, CHECKS, SPEND_QUERIES, SQL_DIR


def all_sql_files():
    return sorted(SQL_DIR.rglob("*.sql"))


def test_every_registered_query_has_a_file():
    for v in BASE_VIEWS:
        assert (SQL_DIR / "base" / f"{v}.sql").exists()
    for q in SPEND_QUERIES:
        assert (SQL_DIR / "spend" / f"{q}.sql").exists()
    for c in CHECKS:
        assert (SQL_DIR / "checks" / f"{c}.sql").exists()


@pytest.mark.parametrize("path", all_sql_files(), ids=lambda p: p.name)
def test_sql_uses_only_known_parameters(path):
    known = set(AuditConfig().sql_params())
    markers = set(_MARKER.findall(path.read_text()))
    assert markers <= known, f"unknown parameters {markers - known}"


@pytest.mark.parametrize("path", all_sql_files(), ids=lambda p: p.name)
def test_sql_avoids_qualify(path):
    # Databricks supports QUALIFY, open-source Spark does not; we keep the SQL runnable in both.
    body = re.sub(r"--.*", "", path.read_text())
    assert "QUALIFY" not in body.upper()


def test_check_outputs_have_standard_columns():
    for c in CHECKS:
        body = (SQL_DIR / "checks" / f"{c}.sql").read_text()
        for col in ("check_id", "workspace_id", "resource_type", "resource_id", "resource_name",
                    "window_cost", "est_savings_window", "evidence"):
            assert col in body, f"{c} is missing {col}"


def test_catalog_is_validated():
    with pytest.raises(ValueError):
        AuditConfig(catalog="system; DROP TABLE x")


def test_required_tags_accepts_comma_string():
    assert AuditConfig(required_tags="team, cost_center").required_tags == ["team", "cost_center"]


def test_bad_tag_rejected():
    with pytest.raises(ValueError):
        AuditConfig(tag_key="team'--")


def test_load_sql_binds_only_used_params():
    text, args = audit.load_sql("base/ca_clusters_latest.sql", AuditConfig())
    assert "system.compute.clusters" in text
    assert args == {}
