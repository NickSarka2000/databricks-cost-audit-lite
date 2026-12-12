import re

from cost_audit.report import to_html, to_markdown, write_report


def test_markdown_has_sections(result):
    md = to_markdown(result)
    assert "# Databricks cost audit" in md
    assert re.search(r"## Top \d+ savings", md)
    assert "nightly_sales_etl" in md
    assert "## Method and assumptions" in md
    assert not re.search(r"\bnan\b", md, re.IGNORECASE)


def test_html_is_escaped_and_complete(result):
    out = to_html(result)
    assert out.startswith("<!DOCTYPE html>")
    assert out.rstrip().endswith("</html>")
    assert "<script" not in out


def test_html_escapes_resource_names(result):
    import copy
    r = copy.deepcopy(result)
    r.findings[0].resource_name = "<img src=x onerror=alert(1)>"
    r.findings[0].kind = "savings"
    r.findings[0].est_savings_monthly = 10 ** 9
    assert "<img src=x" not in to_html(r)


def test_write_report(result, tmp_path):
    paths = write_report(result, str(tmp_path), basename="r")
    assert (tmp_path / "r.md").read_text().startswith("# Databricks cost audit")
    assert (tmp_path / "r.html").exists()
    assert set(paths) == {"markdown", "html"}
