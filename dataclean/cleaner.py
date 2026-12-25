"""Cleaning orchestration: a config object, JSON recipes, before/after."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from . import rules
from .profiler import profile_dataset
from .utils import DataCleanError


@dataclass
class CleanConfig:
    """Which cleaning rules to run, and how."""

    trim: bool = True
    remove_empty_rows: bool = True
    remove_empty_columns: bool = False
    dedupe: bool = True
    snake_case_headers: bool = False
    normalise_dates: bool = True
    normalise_phones: bool = True
    normalise_case: Optional[str] = None  # lower | upper | title
    case_columns: Optional[List[str]] = None
    fill_strategy: Optional[str] = None  # mean|median|mode|constant|drop
    fill_value: str = ""
    fill_columns: Optional[List[str]] = None

    def validate(self) -> None:
        if self.normalise_case not in (None, "lower", "upper", "title"):
            raise DataCleanError(
                f"normalise_case must be lower, upper or title, "
                f"got {self.normalise_case!r}")
        if self.fill_strategy not in (None,) + rules.FILL_STRATEGIES:
            raise DataCleanError(
                f"fill_strategy must be one of {', '.join(rules.FILL_STRATEGIES)}, "
                f"got {self.fill_strategy!r}")


_CONFIG_KEYS = {
    "trim", "remove_empty_rows", "remove_empty_columns", "dedupe",
    "snake_case_headers", "normalise_dates", "normalise_phones",
    "normalise_case", "case_columns", "fill_strategy", "fill_value",
    "fill_columns",
    # Friendly nested spellings accepted in recipe files:
    "fill_missing", "case",
}


def config_from_dict(data: dict) -> CleanConfig:
    """Build a CleanConfig from a recipe dict, rejecting unknown keys."""
    if not isinstance(data, dict):
        raise DataCleanError("Config must be a JSON object")
    unknown = set(data) - _CONFIG_KEYS
    if unknown:
        raise DataCleanError(
            f"Unknown config key(s): {', '.join(sorted(unknown))}. "
            f"Valid keys: {', '.join(sorted(_CONFIG_KEYS))}")
    values = {k: v for k, v in data.items() if k in _CONFIG_KEYS - {"fill_missing", "case"}}
    fill = data.get("fill_missing")
    if isinstance(fill, str):
        values["fill_strategy"] = fill
    elif isinstance(fill, dict):
        if "strategy" in fill:
            values["fill_strategy"] = fill["strategy"]
        if "value" in fill:
            values["fill_value"] = str(fill["value"])
        if "columns" in fill:
            values["fill_columns"] = list(fill["columns"])
    case = data.get("case")
    if isinstance(case, str):
        values["normalise_case"] = case
    elif isinstance(case, dict):
        if "mode" in case:
            values["normalise_case"] = case["mode"]
        if "columns" in case:
            values["case_columns"] = list(case["columns"])
    config = CleanConfig(**values)
    config.validate()
    return config


def load_config(path) -> CleanConfig:
    """Load a JSON clean recipe from *path*."""
    path = Path(path)
    if not path.exists():
        raise DataCleanError(f"Config file not found: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise DataCleanError(f"Config is not valid JSON ({path}): {exc}") from exc
    return config_from_dict(data)


@dataclass
class CleanResult:
    headers: List[str]
    rows: List[List[str]]
    changes: dict = field(default_factory=dict)   # rule name -> count
    flagged_phones: list = field(default_factory=list)
    before: dict = field(default_factory=dict)
    after: dict = field(default_factory=dict)

    @property
    def cells_changed(self) -> int:
        cell_rules = ("trim", "normalise_dates", "normalise_phones",
                      "normalise_case", "fill_missing")
        return sum(self.changes.get(name, 0) for name in cell_rules)

    def summary(self) -> dict:
        return {
            "rows_before": self.before.get("rows"),
            "rows_after": self.after.get("rows"),
            "columns_before": self.before.get("columns"),
            "columns_after": self.after.get("columns"),
            "changes": dict(self.changes),
            "cells_changed": self.cells_changed,
            "flagged_phones": list(self.flagged_phones),
        }


def clean_dataset(headers, rows, config: Optional[CleanConfig] = None) -> CleanResult:
    """Apply the configured rules in a fixed, sensible order.

    Order: trim -> empty rows/columns -> dates -> phones -> case ->
    fill missing -> dedupe -> snake_case headers. Dedupe runs late so rows
    that only become identical after normalising are still caught.
    """
    config = config or CleanConfig()
    config.validate()
    before = profile_dataset(headers, rows)
    changes: dict = {}
    flagged: list = []
    headers, rows = list(headers), [list(r) for r in rows]

    def apply(name, outcome):
        nonlocal headers, rows
        headers, rows, changed = outcome
        changes[name] = changed

    if config.trim:
        apply("trim", rules.trim_whitespace(headers, rows))
    if config.remove_empty_rows:
        apply("remove_empty_rows", rules.remove_empty_rows(headers, rows))
    if config.remove_empty_columns:
        apply("remove_empty_columns", rules.remove_empty_columns(headers, rows))
    if config.normalise_dates:
        apply("normalise_dates", rules.normalise_dates(headers, rows))
    if config.normalise_phones:
        headers, rows, changed, flagged = rules.normalise_phones(headers, rows)
        changes["normalise_phones"] = changed
    if config.normalise_case:
        apply("normalise_case", rules.normalise_case(
            headers, rows, mode=config.normalise_case,
            columns=config.case_columns))
    if config.fill_strategy:
        apply("fill_missing", rules.fill_missing(
            headers, rows, strategy=config.fill_strategy,
            constant=config.fill_value, columns=config.fill_columns))
    if config.dedupe:
        apply("dedupe", rules.dedupe_rows(headers, rows))
    if config.snake_case_headers:
        apply("snake_case_headers", rules.rename_headers_snake_case(headers, rows))

    after = profile_dataset(headers, rows)
    return CleanResult(headers=headers, rows=rows, changes=changes,
                       flagged_phones=flagged, before=before, after=after)
