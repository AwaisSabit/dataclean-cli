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
