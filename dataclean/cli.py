"""Command-line interface: ``dataclean profile|clean|report``.

Exit codes: 0 success, 1 a user-facing error (missing/empty file, bad
config), 2 command-line usage errors (argparse default).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .cleaner import CleanConfig, clean_dataset, load_config
from .profiler import profile_dataset
from .report import (format_clean_text, format_profile_text, write_html_report,
                     write_json_report)
from .rules import FILL_STRATEGIES
from .utils import DataCleanError, read_csv, write_csv


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dataclean",
        description="Profile and clean messy CSV files from the command line.")
    parser.add_argument("--version", action="version",
                        version=f"dataclean {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="command")

    def common(p):
        p.add_argument("input", help="input CSV file")
        p.add_argument("-v", "--verbose", action="store_true",
                       help="print extra detail")
        p.add_argument("-q", "--quiet", action="store_true",
                       help="print as little as possible")

    profile = sub.add_parser(
        "profile", help="profile a CSV: types, missing, stats, outliers",
        description="Profile a CSV file and print the result.")
    common(profile)
    profile.add_argument("--top", type=int, default=5,
                         help="top values/examples per column (default 5)")
    profile.add_argument("--json", metavar="PATH",
                         help="also write the profile as JSON to PATH")
    profile.add_argument("--html", metavar="PATH",
                         help="also write a standalone HTML report to PATH")

    clean = sub.add_parser(
        "clean", help="clean a CSV and write the result plus a report",
        description="Clean a CSV file. Defaults: trim, drop empty rows, "
                    "normalise dates and phones, remove duplicates.")
    common(clean)
    clean.add_argument("-o", "--output", metavar="PATH",
                       help="cleaned CSV path (default: <input>.cleaned.csv)")
    clean.add_argument("--report", metavar="PATH",
                       help="write the before/after report as JSON to PATH")
    clean.add_argument("--html", metavar="PATH",
                       help="write a standalone HTML report to PATH")
    clean.add_argument("--config", metavar="PATH",
                       help="JSON clean recipe (see examples/recipe.json)")
    clean.add_argument("--dry-run", action="store_true",
                       help="show what would change, write nothing")
    clean.add_argument("--fill", choices=FILL_STRATEGIES, metavar="STRATEGY",
                       help="fill missing values: " + ", ".join(FILL_STRATEGIES))
    clean.add_argument("--fill-value", default="",
                       help="constant used with --fill constant")
    clean.add_argument("--case", choices=("lower", "upper", "title"),
                       help="normalise case of text columns")
    clean.add_argument("--snake-case", action="store_true",
                       help="rename headers to snake_case")
    clean.add_argument("--remove-empty-columns", action="store_true",
                       help="drop columns that are entirely missing")
    clean.add_argument("--no-trim", action="store_true", help="do not trim cells")
    clean.add_argument("--no-dedupe", action="store_true",
                       help="keep duplicate rows")
    clean.add_argument("--no-dates", action="store_true",
                       help="do not normalise dates to ISO")
    clean.add_argument("--no-phones", action="store_true",
                       help="do not normalise phone numbers")

    report = sub.add_parser(
        "report", help="write a JSON and/or HTML profile report",
        description="Profile a CSV and export the report. With no --json "
                    "or --html, the JSON report is printed to stdout.")
    common(report)
    report.add_argument("--top", type=int, default=5,
                        help="top values/examples per column (default 5)")
    report.add_argument("--json", metavar="PATH", help="write JSON report to PATH")
    report.add_argument("--html", metavar="PATH",
                        help="write standalone HTML report to PATH")
    return parser
