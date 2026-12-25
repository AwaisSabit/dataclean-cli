import json

import pytest

from dataclean.cleaner import (CleanConfig, clean_dataset, config_from_dict,
                               load_config)
from dataclean.utils import DataCleanError

HEADERS = ["Full Name", "Age", "Phone", "Joined Date"]
ROWS = [
    [" Ali Khan ", "21", "0321-1234567", "12/01/2026"],
    ["Ayesha Tariq", "", "0333 9876543", "2026-01-15"],
    [" Ali Khan ", "21", "0321-1234567", "12/01/2026"],
    ["", "", "", ""],
]


def test_clean_dataset_defaults():
    result = clean_dataset(HEADERS, ROWS)
    assert result.before["rows"] == 4
    assert result.after["rows"] == 2  # empty row + duplicate removed
    assert result.rows[0] == ["Ali Khan", "21", "+92 321 1234567", "2026-01-12"]
    assert result.changes["dedupe"] == 1
    assert result.changes["remove_empty_rows"] == 1
    assert result.cells_changed > 0


def test_clean_dataset_summary_shape():
    summary = clean_dataset(HEADERS, ROWS).summary()
    assert summary["rows_before"] == 4
    assert summary["rows_after"] == 2
    assert summary["columns_before"] == 4
    assert "trim" in summary["changes"]


def test_clean_with_fill_and_snake_case():
    config = CleanConfig(fill_strategy="median", fill_columns=["Age"],
                         snake_case_headers=True)
    result = clean_dataset(HEADERS, ROWS, config)
    assert result.headers == ["full_name", "age", "phone", "joined_date"]
    assert result.rows[1][1] == "21"  # median of the known ages


def test_clean_flagged_phones_reported():
    result = clean_dataset(["Phone"], [["12345"], ["0321-1234567"]])
    assert result.flagged_phones == [{"column": "Phone", "value": "12345"}]
    assert result.rows[0] == ["12345"]  # left unchanged, not guessed


def test_config_from_dict_nested():
    config = config_from_dict({
        "snake_case_headers": True,
        "fill_missing": {"strategy": "mean", "columns": ["Age"]},
        "case": {"mode": "title", "columns": ["City"]},
    })
    assert config.snake_case_headers is True
    assert config.fill_strategy == "mean"
    assert config.fill_columns == ["Age"]
    assert config.normalise_case == "title"


def test_config_from_dict_rejects_unknown_keys():
    with pytest.raises(DataCleanError):
        config_from_dict({"make_it_perfect": True})


def test_config_validation():
    with pytest.raises(DataCleanError):
        config_from_dict({"fill_strategy": "guess"})
    with pytest.raises(DataCleanError):
        CleanConfig(normalise_case="shout").validate()


def test_load_config_file(tmp_path):
    path = tmp_path / "recipe.json"
    path.write_text(json.dumps({"dedupe": False, "fill_missing": "mode"}),
                    encoding="utf-8")
    config = load_config(path)
    assert config.dedupe is False
    assert config.fill_strategy == "mode"


def test_load_config_errors(tmp_path):
    with pytest.raises(DataCleanError):
        load_config(tmp_path / "missing.json")
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(DataCleanError):
        load_config(bad)
