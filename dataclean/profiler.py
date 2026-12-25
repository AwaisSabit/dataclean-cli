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
