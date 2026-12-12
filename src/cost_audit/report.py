"""Turns an AuditResult into a Markdown and a self-contained HTML report."""

from __future__ import annotations

import html
from pathlib import Path

from .audit import CHECKS, AuditResult

SPEND_TABLES = [
    ("by_product", "Spend by product and SKU",
     [("billing_origin_product", "Product"), ("sku_name", "SKU"), ("cost", "Cost")]),
    ("by_job", "Most expensive jobs",
     [("job_name", "Job"), ("workspace_id", "Workspace"), ("runs", "Runs"), ("cost", "Cost")]),
    ("by_cluster", "Most expensive compute (job clusters rolled up to their job)",
     [("resource_name", "Compute"), ("cluster_source", "Source"), ("owner", "Owner"),
      ("clusters", "Clusters"), ("cost", "Cost")]),
    ("by_warehouse", "SQL warehouses",
     [("warehouse_name", "Warehouse"), ("warehouse_type", "Type"), ("warehouse_size", "Size"),
      ("auto_stop_minutes", "Auto-stop (min)"), ("cost", "Cost")]),
    ("by_tag", "Spend by tag", [("tag_value", "Tag value"), ("cost", "Cost")]),
]
SPEND_ROWS = 10


def money(x) -> str:
    if x is None:
        return "n/a"
    x = float(x)
    return f"${x:,.0f}" if abs(x) >= 100 else f"${x:,.2f}"


def _cell(key, value) -> str:
    if key == "cost":
        return money(value)
    return "" if value is None else str(value)


def _assumptions(r: AuditResult) -> list[str]:
    c = r.config
    return [
        f"Costs are list prices from system.billing.list_prices ({c.currency_code})"
        + (f" less a {c.discount_rate:.0%} discount" if c.discount_rate else "")
        + ". They cover Databricks DBUs only; cloud VM and storage costs for classic compute are extra.",
        "Monthly figures scale the window to 30.4 days.",
        f"An idle minute is one where cluster-average CPU is under {c.idle_cpu_pct:g}%. Idle savings count "
        f"idle time past {c.target_autoterm_minutes} minutes in each idle stretch.",
        f"Warehouse savings assume one idle tail per active day, cut to {c.target_auto_stop_minutes} minutes.",
        "The total avoids double counting: on each resource it keeps only the largest of overlapping "
        "findings and caps the saving at that resource's spend.",
    ]


def _summary(r: AuditResult) -> dict:
    combined = r.combined_monthly_savings()
    return dict(
        window=f"{r.window_start:%Y-%m-%d} to {r.window_end:%Y-%m-%d} (end exclusive)",
        spend=money(r.total_cost),
        monthly=money(r.monthly_spend),
        savings=money(combined),
        pct=f"{combined / r.monthly_spend:.0%}" if r.monthly_spend > 0 else "n/a",
    )


# --------------------------------------------------------------------------------------------- Markdown
def _md_table(headers, rows) -> str:
    esc = lambda v: str(v).replace("|", "\\|").replace("\n", " ")  # noqa: E731
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(esc(v) for v in row) + " |" for row in rows]
    return "\n".join(out)


def to_markdown(r: AuditResult) -> str:
    s = _summary(r)
    top = r.top_findings()
    lines = [
        "# Databricks cost audit",
        "",
        f"**Window:** {s['window']}  ",
        f"**Generated:** {r.generated_at:%Y-%m-%d %H:%M} UTC",
        "",
        f"- Spend in window: **{s['spend']}** (about {s['monthly']} a month)",
        f"- Estimated recoverable: **{s['savings']} a month** ({s['pct']} of spend)",
        f"- Findings with a dollar saving: {len(r.savings_findings())}",
    ]
    if r.unpriced_usage_rows:
        lines.append(f"- {r.unpriced_usage_rows} usage records had no matching list price and count as $0.")
    lines += ["", f"## Top {len(top)} savings", ""]
    if top:
        lines.append(_md_table(
            ["#", "Finding", "Resource", "Workspace", "Monthly saving", "Confidence", "Evidence", "Fix"],
            [[i, f.title, f"{f.resource_name} ({f.resource_type})", f.workspace_id,
              money(f.est_savings_monthly), f.confidence, f.evidence, f.fix] for i, f in enumerate(top, 1)]))
    else:
        lines.append("No savings found in this window.")

    config = [f for f in r.findings if f.kind == "config"]
    if config:
        lines += ["", "## Settings to change", "",
                  _md_table(["Finding", "Resource", "Workspace", "Spend in window", "Evidence", "Fix"],
                            [[f.title, f.resource_name, f.workspace_id, money(f.window_cost), f.evidence, f.fix]
                             for f in config])]
    vis = [f for f in r.findings if f.kind == "visibility"]
    if vis:
        lines += ["", "## Spend nobody owns", "",
                  _md_table(["Resource", "Untagged spend in window", "Evidence", "Fix"],
                            [[f.resource_name, money(f.window_cost), f.evidence, f.fix] for f in vis])]

    lines += ["", "## Where the money goes"]
    for key, title, cols in SPEND_TABLES:
        rows = r.spend.get(key) or []
        if not rows:
            continue
        lines += ["", f"### {title}", "",
                  _md_table([c[1] for c in cols], [[_cell(k, row.get(k)) for k, _ in cols]
                                                  for row in rows[:SPEND_ROWS]])]

    if r.skipped:
        lines += ["", "## Checks that couldn't run", "",
                  _md_table(["Check", "Reason"], [[k, v] for k, v in r.skipped.items()])]
    lines += ["", "## Method and assumptions", ""] + [f"- {a}" for a in _assumptions(r)]
    lines += ["", "Checks run: " + ", ".join(CHECKS) + ".", ""]
    return "\n".join(lines)


# ------------------------------------------------------------------------------------------------- HTML
_CSS = """
body{font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;margin:2rem auto;max-width:1100px;
color:#1d2433;padding:0 1rem;line-height:1.45}
h1{margin-bottom:.2rem}h2{margin-top:2.2rem;border-bottom:1px solid #e3e6ec;padding-bottom:.3rem}
.meta{color:#5b6475;margin-top:0}
.kpis{display:flex;gap:1rem;flex-wrap:wrap;margin:1.2rem 0}
.kpi{border:1px solid #e3e6ec;border-radius:8px;padding:.8rem 1rem;min-width:200px}
.kpi .v{font-size:1.6rem;font-weight:600}.kpi .l{color:#5b6475;font-size:.85rem}
table{border-collapse:collapse;width:100%;font-size:.88rem;margin:.6rem 0}
th,td{border-bottom:1px solid #e3e6ec;padding:.45rem .5rem;text-align:left;vertical-align:top}
th{background:#f6f7f9;font-weight:600}td.n{text-align:right;white-space:nowrap}
.bar{background:#2f6fde;height:8px;border-radius:4px;margin-top:4px}
.conf{font-size:.75rem;padding:1px 6px;border-radius:10px;background:#eef1f6;white-space:nowrap}
.conf.high{background:#dff3e6}.conf.low{background:#fbefd9}
ul.assume li{margin:.2rem 0;color:#3b4252}
"""


def _h(x) -> str:
    return html.escape("" if x is None else str(x))


def _html_table(headers, rows, numeric=()) -> str:
    head = "".join(f"<th>{_h(h)}</th>" for h in headers)
    body = ""
    for row in rows:
        body += "<tr>" + "".join(
            f'<td class="n">{c}</td>' if i in numeric else f"<td>{c}</td>" for i, c in enumerate(row)) + "</tr>"
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def to_html(r: AuditResult) -> str:
    s = _summary(r)
    top = r.top_findings()
    biggest = max([f.est_savings_monthly for f in top] or [1])
    parts = [
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width, initial-scale=1'>",
        f"<title>Databricks cost audit {r.window_start:%Y-%m-%d}</title><style>{_CSS}</style></head><body>",
        "<h1>Databricks cost audit</h1>",
        f"<p class='meta'>Window {_h(s['window'])} &middot; generated {r.generated_at:%Y-%m-%d %H:%M} UTC</p>",
        "<div class='kpis'>",
        f"<div class='kpi'><div class='v'>{_h(s['spend'])}</div><div class='l'>Spend in window</div></div>",
        f"<div class='kpi'><div class='v'>{_h(s['monthly'])}</div><div class='l'>Monthly run rate</div></div>",
        f"<div class='kpi'><div class='v'>{_h(s['savings'])}</div>"
        f"<div class='l'>Estimated recoverable per month ({_h(s['pct'])})</div></div>",
        "</div>",
    ]
    if r.unpriced_usage_rows:
        parts.append(f"<p>{r.unpriced_usage_rows} usage records had no matching list price and count as $0.</p>")

    parts.append(f"<h2>Top {len(top)} savings</h2>")
    if top:
        rows = []
        for i, f in enumerate(top, 1):
            width = max(2, int(100 * f.est_savings_monthly / biggest))
            rows.append([
                str(i),
                f"<b>{_h(f.title)}</b><br>{_h(f.resource_name)} ({_h(f.resource_type)}, workspace "
                f"{_h(f.workspace_id)})",
                f"{_h(money(f.est_savings_monthly))}<div class='bar' style='width:{width}%'></div>",
                f"<span class='conf {_h(f.confidence)}'>{_h(f.confidence)}</span>",
                _h(f.evidence),
                _h(f.fix),
            ])
        parts.append(_html_table(["#", "Finding", "Monthly saving", "Confidence", "Evidence", "Fix"], rows,
                                 numeric=(0,)))
    else:
        parts.append("<p>No savings found in this window.</p>")

    config = [f for f in r.findings if f.kind == "config"]
    if config:
        parts.append("<h2>Settings to change</h2>")
        parts.append(_html_table(
            ["Finding", "Resource", "Workspace", "Spend in window", "Evidence", "Fix"],
            [[_h(f.title), _h(f.resource_name), _h(f.workspace_id), _h(money(f.window_cost)), _h(f.evidence),
              _h(f.fix)] for f in config], numeric=(3,)))
    vis = [f for f in r.findings if f.kind == "visibility"]
    if vis:
        parts.append("<h2>Spend nobody owns</h2>")
        parts.append(_html_table(
            ["Resource", "Untagged spend in window", "Evidence", "Fix"],
            [[_h(f.resource_name), _h(money(f.window_cost)), _h(f.evidence), _h(f.fix)] for f in vis],
            numeric=(1,)))

    parts.append("<h2>Where the money goes</h2>")
    for key, title, cols in SPEND_TABLES:
        rows = r.spend.get(key) or []
        if not rows:
            continue
        parts.append(f"<h3>{_h(title)}</h3>")
        num = tuple(i for i, (k, _) in enumerate(cols) if k in ("cost", "runs", "clusters", "auto_stop_minutes"))
        parts.append(_html_table([c[1] for c in cols],
                                 [[_h(_cell(k, row.get(k))) for k, _ in cols] for row in rows[:SPEND_ROWS]],
                                 numeric=num))

    if r.skipped:
        parts.append("<h2>Checks that couldn't run</h2>")
        parts.append(_html_table(["Check", "Reason"], [[_h(k), _h(v)] for k, v in r.skipped.items()]))
    parts.append("<h2>Method and assumptions</h2><ul class='assume'>")
    parts += [f"<li>{_h(a)}</li>" for a in _assumptions(r)]
    parts.append("</ul></body></html>")
    return "\n".join(parts)


def write_report(r: AuditResult, output_dir: str, basename: str | None = None) -> dict:
    """Write <basename>.md and <basename>.html to output_dir (a local path or a /Volumes/... path)."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    basename = basename or f"cost_audit_{r.window_end:%Y%m%d}"
    paths = {"markdown": out / f"{basename}.md", "html": out / f"{basename}.html"}
    paths["markdown"].write_text(to_markdown(r))
    paths["html"].write_text(to_html(r))
    return {k: str(v) for k, v in paths.items()}
