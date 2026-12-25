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
