"""Shared helpers: reading/writing CSV, sniffing, and small text utilities.

Everything here uses only the standard library so DataClean installs with
no runtime dependencies.
"""

from __future__ import annotations

import csv
import io
import re
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple

# Values treated as "missing" wherever they appear (case-insensitive).
MISSING_TOKENS = {"", "na", "n/a", "null", "none", "nan", "-", "--", "?"}

_DELIMITER_CANDIDATES = [",", ";", "\t", "|"]


class DataCleanError(Exception):
    """A user-facing error (bad file, empty CSV, bad config, ...)."""


def is_missing(value) -> bool:
    """Return True when *value* should count as missing."""
    if value is None:
        return True
    return str(value).strip().lower() in MISSING_TOKENS


def detect_encoding(raw: bytes) -> str:
    """Best-effort encoding detection for raw CSV bytes.

    Tries UTF-8 (with or without BOM) first, then Windows-1252, and finally
    falls back to latin-1, which can decode any byte sequence.
    """
    if raw.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    for encoding in ("utf-8", "cp1252"):
        try:
            raw.decode(encoding)
            return encoding
        except UnicodeDecodeError:
            continue
    return "latin-1"


def detect_delimiter(sample: str) -> str:
    """Sniff the delimiter from a text sample, defaulting to a comma."""
    if not sample.strip():
        return ","
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters="".join(_DELIMITER_CANDIDATES))
        return dialect.delimiter
    except csv.Error:
        pass
    # Fall back to whichever candidate appears most in the first line.
    first_line = sample.splitlines()[0] if sample.splitlines() else ""
    counts = {d: first_line.count(d) for d in _DELIMITER_CANDIDATES}
    best = max(counts, key=counts.get)
    return best if counts[best] > 0 else ","


def read_csv(path) -> Tuple[List[str], List[List[str]], dict]:
    """Read a CSV file.

    Returns ``(headers, rows, meta)`` where every row is padded/truncated to
    the header width and ``meta`` records the detected encoding/delimiter.
    Raises :class:`DataCleanError` for a missing or empty file.
    """
    path = Path(path)
    if not path.exists():
        raise DataCleanError(f"File not found: {path}")
    if not path.is_file():
        raise DataCleanError(f"Not a file: {path}")
    raw = path.read_bytes()
    if not raw.strip():
        raise DataCleanError(f"File is empty: {path}")
    encoding = detect_encoding(raw)
    text = raw.decode(encoding)
    delimiter = detect_delimiter(text[:8192])
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    records = [row for row in reader]
    # Drop trailing blank lines the reader surfaces as [].
    while records and len(records[-1]) == 0:
        records.pop()
    if not records:
        raise DataCleanError(f"No rows found in: {path}")
    headers = [h.strip() for h in records[0]]
    if not headers or all(h == "" for h in headers):
        raise DataCleanError(f"No header row found in: {path}")
    width = len(headers)
    rows: List[List[str]] = []
    ragged = 0
    for record in records[1:]:
        if len(record) != width:
            ragged += 1
        padded = (record + [""] * width)[:width]
        rows.append(padded)
    meta = {"encoding": encoding, "delimiter": delimiter, "ragged_rows": ragged,
            "path": str(path)}
    return headers, rows, meta


def write_csv(path, headers: Sequence[str], rows: Iterable[Sequence[str]],
              delimiter: str = ",") -> Path:
    """Write headers + rows to *path* as UTF-8 CSV. Returns the path."""
    path = Path(path)
    if path.parent and str(path.parent) not in ("", "."):
        path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, delimiter=delimiter)
        writer.writerow(list(headers))
        for row in rows:
            writer.writerow(list(row))
    return path


_INT_RE = re.compile(r"^[+-]?\d+$")
_FLOAT_RE = re.compile(r"^[+-]?(\d+\.\d*|\.\d+|\d+)([eE][+-]?\d+)?$")
BOOL_TOKENS = {"true", "false", "yes", "no"}

# Accepted date layouts, day-first where ambiguous (common in Pakistan/UK).
DATE_FORMATS = (
    "%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y",
    "%d %b %Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y",
    "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%d/%m/%Y %H:%M",
)


def snake_case(name: str) -> str:
    """Turn a header like ``Full Name (PKR)`` into ``full_name_pkr``."""
    text = str(name).strip()
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", text)  # camelCase -> camel_Case
    text = re.sub(r"[^0-9a-zA-Z]+", "_", text)
    text = re.sub(r"_+", "_", text).strip("_").lower()
    if not text:
        return "column"
    if text[0].isdigit():
        text = "col_" + text
    return text


def unique_headers(headers: Sequence[str]) -> List[str]:
    """De-duplicate headers by suffixing repeats: name, name_2, name_3."""
    seen = {}
    result = []
    for header in headers:
        base = header if header else "column"
        count = seen.get(base, 0) + 1
        seen[base] = count
        result.append(base if count == 1 else f"{base}_{count}")
    return result


def parse_bool(value: str):
    """Return True/False for bool tokens, else None."""
    token = str(value).strip().lower()
    if token in ("true", "yes"):
        return True
    if token in ("false", "no"):
        return False
    return None


def parse_int(value: str):
    text = str(value).strip().replace(",", "")
    return int(text) if _INT_RE.match(text) else None


def parse_float(value: str):
    text = str(value).strip().replace(",", "").rstrip("%")
    if not _FLOAT_RE.match(text):
        return None
    try:
        return float(text)
    except ValueError:
        return None


def parse_date(value: str):
    """Parse a date in any supported layout; return a date or None."""
    from datetime import datetime

    text = str(value).strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def format_number(value: float) -> str:
    """Format a float without pointless trailing zeros (12.0 -> '12')."""
    if value == int(value) and abs(value) < 1e15:
        return str(int(value))
    return f"{value:.6f}".rstrip("0").rstrip(".")
