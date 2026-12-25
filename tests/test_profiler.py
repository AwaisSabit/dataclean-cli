import pytest

from dataclean.profiler import (find_outliers, infer_type, numeric_stats,
                                percentile, profile_column, profile_dataset)


@pytest.mark.parametrize("values,expected", [
    (["1", "2", "3"], "int"),
    (["1.5", "2", "3.25"], "float"),
    (["2026-01-01", "12/02/2026"], "date"),
    (["true", "false", "yes"], "bool"),
    (["Ali", "Ayesha"], "text"),
    (["", "NA", ""], "empty"),
    (["21", "", "22"], "int"),
])
def test_infer_type(values, expected):
    assert infer_type(values) == expected


def test_numeric_stats():
    stats = numeric_stats([10, 20, 30, 40])
    assert stats["min"] == 10
    assert stats["max"] == 40
    assert stats["mean"] == 25
    assert stats["median"] == 25
    assert stats["sum"] == 100
    assert stats["stdev"] > 0


def test_percentile():
    assert percentile([1, 2, 3, 4], 50) == 2.5
    assert percentile([5], 90) == 5


def test_find_outliers_iqr():
    values = [20, 21, 22, 20, 21, 22, 999]
    assert find_outliers(values) == [999]


def test_find_outliers_none_for_small_or_flat():
    assert find_outliers([1, 2, 100]) == []
    assert find_outliers([7, 7, 7, 7, 7]) == []


def test_profile_column_counts():
    profile = profile_column("City", ["Lahore", "Karachi", "Lahore", ""])
    assert profile["type"] == "text"
    assert profile["missing"] == 1
    assert profile["missing_pct"] == 25.0
    assert profile["unique"] == 2
    assert profile["duplicate_values"] == 1
    assert profile["top_values"][0] == {"value": "Lahore", "count": 2}
    assert "Lahore" in profile["examples"]


def test_profile_column_numeric_and_outliers():
    profile = profile_column("Age", ["20", "21", "22", "20", "21", "22", "999"])
    assert profile["type"] == "int"
    assert profile["numeric"]["max"] == 999
    assert profile["outliers"]["count"] == 1


def test_profile_column_date_range():
    profile = profile_column("Joined", ["2026-01-12", "03 Feb 2026"])
    assert profile["date_range"] == {"min": "2026-01-12", "max": "2026-02-03"}


def test_profile_dataset_duplicates_and_missing():
    headers = ["name", "age"]
    rows = [["Ali", "21"], ["Ali", "21"], ["Ayesha", ""], ["", ""]]
    profile = profile_dataset(headers, rows)
    assert profile["rows"] == 4
    assert profile["columns"] == 2
    assert profile["duplicate_rows"] == 1
    assert profile["empty_rows"] == 1
    assert profile["missing_cells"] == 3
