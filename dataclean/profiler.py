"""Column and dataset profiling: types, missing values, stats, outliers."""

from __future__ import annotations

import statistics
from collections import Counter
from typing import List, Sequence

from .utils import is_missing, parse_bool, parse_date, parse_float, parse_int

# A type wins when at least this share of non-missing values matches it.
_TYPE_THRESHOLD = 0.9


def infer_type(values: Sequence[str]) -> str:
    """Infer a column type: int, float, date, bool, text or empty."""
    present = [v for v in values if not is_missing(v)]
    if not present:
        return "empty"
    total = len(present)

    def share(predicate) -> float:
        return sum(1 for v in present if predicate(v)) / total

    if share(lambda v: parse_bool(v) is not None) >= _TYPE_THRESHOLD:
        return "bool"
    if share(lambda v: parse_int(v) is not None) >= _TYPE_THRESHOLD:
        return "int"
    if share(lambda v: parse_float(v) is not None) >= _TYPE_THRESHOLD:
        return "float"
    if share(lambda v: parse_date(v) is not None) >= _TYPE_THRESHOLD:
        return "date"
    return "text"


def percentile(sorted_values: Sequence[float], pct: float) -> float:
    """Linear-interpolation percentile of already-sorted values."""
    if not sorted_values:
        raise ValueError("percentile of an empty sequence")
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    rank = (pct / 100.0) * (len(sorted_values) - 1)
    low = int(rank)
    high = min(low + 1, len(sorted_values) - 1)
    fraction = rank - low
    return sorted_values[low] + (sorted_values[high] - sorted_values[low]) * fraction


def numeric_stats(values: Sequence[float]) -> dict:
    """Summary statistics for a list of numbers (must be non-empty)."""
    ordered = sorted(values)
    stats = {
        "count": len(ordered),
        "min": ordered[0],
        "max": ordered[-1],
        "mean": statistics.fmean(ordered),
        "median": statistics.median(ordered),
        "stdev": statistics.pstdev(ordered) if len(ordered) > 1 else 0.0,
        "q1": percentile(ordered, 25),
        "q3": percentile(ordered, 75),
        "sum": sum(ordered),
    }
    return stats


def find_outliers(values: Sequence[float]) -> List[float]:
    """Values outside 1.5 * IQR from the quartiles (Tukey fences)."""
    if len(values) < 4:
        return []
    ordered = sorted(values)
    q1, q3 = percentile(ordered, 25), percentile(ordered, 75)
    iqr = q3 - q1
    if iqr == 0:
        return []
    low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return [v for v in values if v < low or v > high]



def profile_column(name: str, values: Sequence[str], top_n: int = 5) -> dict:
    """Profile one column: type, missing, uniques, duplicates, examples."""
    total = len(values)
    present = [v for v in values if not is_missing(v)]
    missing = total - len(present)
    counter = Counter(v.strip() for v in present)
    column_type = infer_type(values)
    profile = {
        "name": name,
        "type": column_type,
        "count": total,
        "missing": missing,
        "missing_pct": round(100.0 * missing / total, 2) if total else 0.0,
        "unique": len(counter),
        "duplicate_values": sum(c - 1 for c in counter.values() if c > 1),
        "top_values": [
            {"value": value, "count": count}
            for value, count in counter.most_common(top_n)
        ],
        "examples": list(dict.fromkeys(v.strip() for v in present))[:top_n],
    }
    if column_type in ("int", "float"):
        numbers = [n for n in (parse_float(v) for v in present) if n is not None]
        if numbers:
            profile["numeric"] = numeric_stats(numbers)
            outliers = find_outliers(numbers)
            profile["outliers"] = {"count": len(outliers),
                                   "values": outliers[:20]}
    if column_type == "date":
        dates = [d for d in (parse_date(v) for v in present) if d is not None]
        if dates:
            profile["date_range"] = {"min": min(dates).isoformat(),
                                     "max": max(dates).isoformat()}
    if column_type == "text" and present:
        lengths = [len(v.strip()) for v in present]
        profile["text"] = {"min_length": min(lengths),
                           "max_length": max(lengths),
                           "mean_length": round(statistics.fmean(lengths), 2)}
    return profile


def profile_dataset(headers: Sequence[str], rows: Sequence[Sequence[str]],
                    top_n: int = 5, meta: dict | None = None) -> dict:
    """Profile a whole dataset, including full-row duplicate counts."""
    columns = []
    for index, header in enumerate(headers):
        values = [row[index] if index < len(row) else "" for row in rows]
        columns.append(profile_column(header, values, top_n=top_n))
    row_tuples = [tuple(row) for row in rows]
    duplicate_rows = len(row_tuples) - len(set(row_tuples))
    empty_rows = sum(1 for row in rows if all(is_missing(c) for c in row))
    total_cells = len(headers) * len(rows)
    missing_cells = sum(c["missing"] for c in columns)
    return {
        "rows": len(rows),
        "columns": len(headers),
        "headers": list(headers),
        "duplicate_rows": duplicate_rows,
        "empty_rows": empty_rows,
        "total_cells": total_cells,
        "missing_cells": missing_cells,
        "missing_pct": round(100.0 * missing_cells / total_cells, 2)
        if total_cells else 0.0,
        "meta": meta or {},
        "column_profiles": columns,
    }
