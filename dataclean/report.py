"""Human-readable text, JSON and standalone HTML reports."""

from __future__ import annotations

import html
import json
from pathlib import Path


def _fmt(value) -> str:
    if isinstance(value, float):
        return f"{value:.4g}"
    return str(value)


def format_profile_text(profile: dict) -> str:
    """Render a dataset profile as plain text for the terminal."""
    lines = []
    meta = profile.get("meta") or {}
    lines.append("Dataset profile")
    lines.append("=" * 60)
    lines.append(f"Rows: {profile['rows']}   Columns: {profile['columns']}")
    lines.append(f"Duplicate rows: {profile['duplicate_rows']}   "
                 f"Empty rows: {profile['empty_rows']}")
    lines.append(f"Missing cells: {profile['missing_cells']} of "
                 f"{profile['total_cells']} ({profile['missing_pct']}%)")
    if meta:
        lines.append(f"Encoding: {meta.get('encoding', '?')}   "
                     f"Delimiter: {meta.get('delimiter', '?')!r}   "
                     f"Ragged rows: {meta.get('ragged_rows', 0)}")
    lines.append("")
    for column in profile["column_profiles"]:
        lines.append(f"{column['name']}  [{column['type']}]")
        lines.append(f"  missing {column['missing']} ({column['missing_pct']}%)"
                     f"   unique {column['unique']}"
                     f"   duplicate values {column['duplicate_values']}")
        if "numeric" in column:
            n = column["numeric"]
            lines.append(f"  min {_fmt(n['min'])}  max {_fmt(n['max'])}  "
                         f"mean {_fmt(n['mean'])}  median {_fmt(n['median'])}  "
                         f"stdev {_fmt(n['stdev'])}")
            out = column.get("outliers", {})
            if out.get("count"):
                lines.append(f"  outliers (IQR): {out['count']} "
                             f"{[_fmt(v) for v in out['values'][:10]]}")
        if "date_range" in column:
            r = column["date_range"]
            lines.append(f"  dates {r['min']} to {r['max']}")
        if column["top_values"]:
            tops = ", ".join(f"{t['value']} ({t['count']})"
                             for t in column["top_values"])
            lines.append(f"  top: {tops}")
        if column["examples"]:
            lines.append(f"  examples: {', '.join(column['examples'])}")
    return "\n".join(lines)


def format_clean_text(summary: dict) -> str:
    """Render a clean summary (before/after + per-rule changes) as text."""
    lines = ["Clean report", "=" * 60]
    lines.append(f"Rows: {summary['rows_before']} -> {summary['rows_after']}   "
                 f"Columns: {summary['columns_before']} -> "
                 f"{summary['columns_after']}")
    lines.append(f"Cells changed: {summary['cells_changed']}")
    for rule, count in summary["changes"].items():
        lines.append(f"  {rule}: {count}")
    flagged = summary.get("flagged_phones") or []
    if flagged:
        lines.append(f"Flagged phone numbers (left unchanged): {len(flagged)}")
        for item in flagged[:20]:
            lines.append(f"  {item['column']}: {item['value']}")
    return "\n".join(lines)


def write_json_report(path, payload: dict) -> Path:
    path = Path(path)
    if path.parent and str(path.parent) not in ("", "."):
        path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    return path


_CSS = """
body{font-family:system-ui,-apple-system,'Segoe UI',sans-serif;margin:2rem auto;
max-width:960px;padding:0 1rem;color:#1c2430;background:#f7f8fa}
h1{font-size:1.6rem} h2{font-size:1.15rem;margin-top:2rem}
table{border-collapse:collapse;width:100%;background:#fff;
box-shadow:0 1px 3px rgba(0,0,0,.08)}
th,td{border:1px solid #dde2e8;padding:.45rem .6rem;text-align:left;
font-size:.92rem;vertical-align:top}
th{background:#eef2f6}
.badge{display:inline-block;padding:.05rem .5rem;border-radius:999px;
background:#e3ecff;color:#17457e;font-size:.8rem}
.cards{display:flex;gap:1rem;flex-wrap:wrap}
.card{background:#fff;border:1px solid #dde2e8;border-radius:10px;
padding:1rem 1.25rem;min-width:140px}
.card b{display:block;font-size:1.4rem}
small{color:#5a6675}
"""


def _esc(value) -> str:
    return html.escape(_fmt(value), quote=True)


def build_html_report(profile: dict, clean_summary: dict | None = None,
                      title: str = "DataClean report") -> str:
    """Build a single self-contained HTML page (inline CSS, no scripts)."""
    cards = [
        ("Rows", profile["rows"]), ("Columns", profile["columns"]),
        ("Duplicate rows", profile["duplicate_rows"]),
        ("Missing cells", f"{profile['missing_cells']} ({profile['missing_pct']}%)"),
    ]
    card_html = "".join(
        f'<div class="card"><b>{_esc(v)}</b><small>{_esc(k)}</small></div>'
        for k, v in cards)
    rows_html = []
    for column in profile["column_profiles"]:
        detail = ""
        if "numeric" in column:
            n = column["numeric"]
            detail = (f"min {_esc(n['min'])}, max {_esc(n['max'])}, "
                      f"mean {_esc(n['mean'])}, median {_esc(n['median'])}, "
                      f"stdev {_esc(n['stdev'])}")
            out = column.get("outliers", {})
            if out.get("count"):
                detail += f"<br>Outliers (IQR): {out['count']}"
        elif "date_range" in column:
            r = column["date_range"]
            detail = f"{_esc(r['min'])} to {_esc(r['max'])}"
        tops = ", ".join(f"{_esc(t['value'])} ({t['count']})"
                         for t in column["top_values"])
        rows_html.append(
            "<tr>"
            f"<td><strong>{_esc(column['name'])}</strong></td>"
            f'<td><span class="badge">{_esc(column["type"])}</span></td>'
            f"<td>{column['missing']} ({column['missing_pct']}%)</td>"
            f"<td>{column['unique']}</td>"
            f"<td>{detail}</td><td>{tops}</td></tr>")
    clean_html = ""
    if clean_summary:
        change_rows = "".join(
            f"<tr><td>{_esc(rule)}</td><td>{count}</td></tr>"
            for rule, count in clean_summary["changes"].items())
        flagged = clean_summary.get("flagged_phones") or []
        flagged_html = ""
        if flagged:
            items = "".join(f"<li>{_esc(f['column'])}: {_esc(f['value'])}</li>"
                            for f in flagged[:50])
            flagged_html = (f"<h2>Flagged phone numbers (left unchanged)</h2>"
                            f"<ul>{items}</ul>")
        clean_html = (
            "<h2>Cleaning summary</h2>"
            f"<p>Rows {clean_summary['rows_before']} &rarr; "
            f"{clean_summary['rows_after']}; columns "
            f"{clean_summary['columns_before']} &rarr; "
            f"{clean_summary['columns_after']}; cells changed "
            f"{clean_summary['cells_changed']}.</p>"
            f"<table><tr><th>Rule</th><th>Changes</th></tr>{change_rows}</table>"
            f"{flagged_html}")
    return (
        "<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
        f"<title>{_esc(title)}</title><style>{_CSS}</style></head><body>"
        f"<h1>{_esc(title)}</h1><div class=\"cards\">{card_html}</div>"
        "<h2>Columns</h2><table><tr><th>Name</th><th>Type</th><th>Missing</th>"
        "<th>Unique</th><th>Details</th><th>Top values</th></tr>"
        + "".join(rows_html) + "</table>" + clean_html +
        "<p><small>Generated by DataClean.</small></p></body></html>\n")


def write_html_report(path, profile: dict, clean_summary: dict | None = None,
                      title: str = "DataClean report") -> Path:
    path = Path(path)
    if path.parent and str(path.parent) not in ("", "."):
        path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(build_html_report(profile, clean_summary, title),
                    encoding="utf-8")
    return path
