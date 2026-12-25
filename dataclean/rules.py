"""Individual cleaning rules.

Each rule takes ``(headers, rows)`` and returns ``(headers, rows, changed)``
where *changed* counts cells (or rows/columns, as documented) it touched.
Rules never mutate their input.
"""

from __future__ import annotations

import copy
import re
import statistics
from collections import Counter
from typing import List, Optional, Sequence, Tuple

from .profiler import infer_type
from .utils import (format_number, is_missing, parse_date, parse_float,
                    snake_case, unique_headers)

Headers = List[str]
Rows = List[List[str]]


def _copy(headers, rows) -> Tuple[Headers, Rows]:
    return list(headers), copy.deepcopy([list(r) for r in rows])


def trim_whitespace(headers, rows):
    """Strip leading/trailing space and collapse inner runs of spaces."""
    headers, rows = _copy(headers, rows)
    changed = 0
    for row in rows:
        for i, cell in enumerate(row):
            cleaned = re.sub(r"\s+", " ", str(cell)).strip()
            if cleaned != cell:
                row[i] = cleaned
                changed += 1
    return headers, rows, changed


def remove_empty_rows(headers, rows):
    """Drop rows where every cell is missing. Changed = rows removed."""
    headers, rows = _copy(headers, rows)
    kept = [r for r in rows if not all(is_missing(c) for c in r)]
    return headers, kept, len(rows) - len(kept)


def remove_empty_columns(headers, rows):
    """Drop columns where every cell is missing. Changed = columns removed."""
    headers, rows = _copy(headers, rows)
    keep = [i for i in range(len(headers))
            if any(not is_missing(row[i]) for row in rows)] if rows else list(range(len(headers)))
    new_headers = [headers[i] for i in keep]
    new_rows = [[row[i] for i in keep] for row in rows]
    return new_headers, new_rows, len(headers) - len(keep)


def dedupe_rows(headers, rows):
    """Remove exact duplicate rows, keeping the first. Changed = rows removed."""
    headers, rows = _copy(headers, rows)
    seen = set()
    kept = []
    for row in rows:
        key = tuple(row)
        if key not in seen:
            seen.add(key)
            kept.append(row)
    return headers, kept, len(rows) - len(kept)


def rename_headers_snake_case(headers, rows):
    """Rename headers to unique snake_case. Changed = headers renamed."""
    headers, rows = _copy(headers, rows)
    new_headers = unique_headers([snake_case(h) for h in headers])
    changed = sum(1 for old, new in zip(headers, new_headers) if old != new)
    return new_headers, rows, changed


def normalise_case(headers, rows, mode: str = "lower",
                   columns: Optional[Sequence[str]] = None):
    """Lower/upper/title-case text columns (all text columns by default)."""
    if mode not in ("lower", "upper", "title"):
        raise ValueError(f"Unknown case mode: {mode!r} (use lower, upper or title)")
    headers, rows = _copy(headers, rows)
    transform = {"lower": str.lower, "upper": str.upper, "title": str.title}[mode]
    targets = []
    for i, header in enumerate(headers):
        if columns is not None:
            if header in columns:
                targets.append(i)
        elif infer_type([r[i] for r in rows]) == "text":
            targets.append(i)
    changed = 0
    for row in rows:
        for i in targets:
            if not is_missing(row[i]):
                new = transform(row[i])
                if new != row[i]:
                    row[i] = new
                    changed += 1
    return headers, rows, changed


FILL_STRATEGIES = ("mean", "median", "mode", "constant", "drop")


def _fill_value(values: List[str], strategy: str, constant: str):
    present = [v for v in values if not is_missing(v)]
    if strategy == "constant":
        return constant
    if not present:
        return None
    if strategy == "mode":
        return Counter(v.strip() for v in present).most_common(1)[0][0]
    numbers = [n for n in (parse_float(v) for v in present) if n is not None]
    if not numbers:
        return None  # mean/median only make sense for numeric columns
    if strategy == "mean":
        return format_number(statistics.fmean(numbers))
    if strategy == "median":
        return format_number(statistics.median(numbers))
    return None


def fill_missing(headers, rows, strategy: str = "mode", constant: str = "",
                 columns: Optional[Sequence[str]] = None):
    """Fill missing cells by mean/median/mode/constant, or drop those rows.

    With ``strategy="drop"`` any row missing a value in a target column is
    removed and *changed* counts removed rows; otherwise it counts cells
    filled. Mean/median skip non-numeric columns (left missing, not faked).
    """
    if strategy not in FILL_STRATEGIES:
        raise ValueError(
            f"Unknown fill strategy: {strategy!r} (use {', '.join(FILL_STRATEGIES)})")
    headers, rows = _copy(headers, rows)
    targets = [i for i, h in enumerate(headers)
               if columns is None or h in columns]
    if strategy == "drop":
        kept = [r for r in rows if all(not is_missing(r[i]) for i in targets)]
        return headers, kept, len(rows) - len(kept)
    changed = 0
    for i in targets:
        fill = _fill_value([r[i] for r in rows], strategy, constant)
        if fill is None:
            continue
        for row in rows:
            if is_missing(row[i]):
                row[i] = fill
                changed += 1
    return headers, rows, changed


_DATE_HINTS = ("date", "dob", "joined", "created", "updated", "birth", "day")
_PHONE_HINTS = ("phone", "mobile", "contact", "tel", "whatsapp", "cell")


def _column_matches(header: str, hints) -> bool:
    lowered = header.lower()
    return any(hint in lowered for hint in hints)


def normalise_dates(headers, rows, columns: Optional[Sequence[str]] = None):
    """Rewrite parseable dates to ISO ``YYYY-MM-DD`` in date-like columns.

    A column qualifies when its name hints at a date or most values parse
    as dates. Unparseable values are left untouched.
    """
    headers, rows = _copy(headers, rows)
    changed = 0
    for i, header in enumerate(headers):
        if columns is not None and header not in columns:
            continue
        values = [r[i] for r in rows if not is_missing(r[i])]
        if not values:
            continue
        parseable = sum(1 for v in values if parse_date(v) is not None)
        if columns is None and not _column_matches(header, _DATE_HINTS) \
                and parseable / len(values) < 0.8:
            continue
        for row in rows:
            if is_missing(row[i]):
                continue
            parsed = parse_date(row[i])
            if parsed is not None and parsed.isoformat() != row[i].strip():
                row[i] = parsed.isoformat()
                changed += 1
    return headers, rows, changed


def normalise_phone(value: str) -> Tuple[str, bool]:
    """Normalise one phone number. Returns ``(value, flagged)``.

    Pakistani mobiles become ``+92 3XX XXXXXXX`` (from 03XX..., 92 3XX... or
    +92...). Other clear international numbers (``+`` plus 7-15 digits) are
    kept in compact ``+digits`` form. Anything ambiguous is returned
    unchanged with ``flagged=True`` so callers can report it, never guessed.
    """
    original = str(value).strip()
    if is_missing(original):
        return original, False
    digits = re.sub(r"\D", "", original)
    # Pakistani mobile: 03XXXXXXXXX (11 digits)
    if re.fullmatch(r"03\d{9}", digits):
        national = digits[1:]
        return f"+92 {national[:3]} {national[3:]}", False
    # Pakistani mobile without trunk zero: 3XXXXXXXXX (10 digits)
    if re.fullmatch(r"3\d{9}", digits):
        return f"+92 {digits[:3]} {digits[3:]}", False
    # Pakistani with country code: 923XXXXXXXXX (12 digits)
    if re.fullmatch(r"923\d{9}", digits):
        national = digits[2:]
        return f"+92 {national[:3]} {national[3:]}", False
    # Generic international, explicitly given with a leading +
    if original.startswith("+") and 7 <= len(digits) <= 15:
        return "+" + digits, False
    return original, True


def normalise_phones(headers, rows, columns: Optional[Sequence[str]] = None):
    """Normalise phone-like columns. Returns (headers, rows, changed, flagged).

    *flagged* lists ``{"column", "value"}`` for numbers left unchanged
    because they were ambiguous.
    """
    headers, rows = _copy(headers, rows)
    changed = 0
    flagged = []
    for i, header in enumerate(headers):
        if columns is not None:
            if header not in columns:
                continue
        elif not _column_matches(header, _PHONE_HINTS):
            continue
        for row in rows:
            if is_missing(row[i]):
                continue
            new, is_flagged = normalise_phone(row[i])
            if is_flagged:
                flagged.append({"column": header, "value": row[i]})
            elif new != row[i]:
                row[i] = new
                changed += 1
    return headers, rows, changed, flagged
