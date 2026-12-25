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
