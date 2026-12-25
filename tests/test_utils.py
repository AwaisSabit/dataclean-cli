import pytest

from dataclean.utils import (DataCleanError, detect_delimiter,
                             detect_encoding, format_number, is_missing,
                             parse_date, parse_float, parse_int, read_csv,
                             snake_case, unique_headers, write_csv)


@pytest.mark.parametrize("value", ["", "  ", "NA", "n/a", "null", "None", "-", None])
def test_is_missing_tokens(value):
    assert is_missing(value)


@pytest.mark.parametrize("value", ["0", "Ali", "2026-01-01"])
def test_is_missing_false(value):
    assert not is_missing(value)


def test_snake_case_basic():
    assert snake_case("Full Name") == "full_name"
    assert snake_case("Joined Date") == "joined_date"


def test_snake_case_punctuation_and_camel():
    assert snake_case("Score (PKR)") == "score_pkr"
    assert snake_case("fullName") == "full_name"
    assert snake_case("  Age  ") == "age"


def test_snake_case_edge_cases():
    assert snake_case("") == "column"
    assert snake_case("123") == "col_123"


def test_unique_headers():
    assert unique_headers(["name", "name", "city", "name"]) == \
        ["name", "name_2", "city", "name_3"]


def test_parse_numbers():
    assert parse_int("42") == 42
    assert parse_int("1,000") == 1000
    assert parse_int("4.5") is None
    assert parse_float("4.5") == 4.5
    assert parse_float("88%") == 88.0
    assert parse_float("abc") is None


def test_parse_date_formats():
    assert parse_date("2026-01-12").isoformat() == "2026-01-12"
    assert parse_date("12/01/2026").isoformat() == "2026-01-12"  # day-first
    assert parse_date("03 Feb 2026").isoformat() == "2026-02-03"
    assert parse_date("not a date") is None


def test_format_number():
    assert format_number(12.0) == "12"
    assert format_number(21.5) == "21.5"
    assert format_number(0.1 + 0.2) == "0.3"


def test_detect_delimiter():
    assert detect_delimiter("a,b,c\n1,2,3\n") == ","
    assert detect_delimiter("a;b;c\n1;2;3\n") == ";"
    assert detect_delimiter("a\tb\tc\n1\t2\t3\n") == "\t"


def test_detect_encoding():
    assert detect_encoding("name\nAli\n".encode("utf-8")) == "utf-8"
    assert detect_encoding(b"\xef\xbb\xbfname\nAli\n") == "utf-8-sig"


def test_read_csv_roundtrip(tmp_path):
    path = tmp_path / "data.csv"
    write_csv(path, ["name", "city"], [["Ali", "Lahore"], ["Ayesha", "Karachi"]])
    headers, rows, meta = read_csv(path)
    assert headers == ["name", "city"]
    assert rows == [["Ali", "Lahore"], ["Ayesha", "Karachi"]]
    assert meta["delimiter"] == ","


def test_read_csv_semicolon_and_ragged(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("name;age\nAli;21\nAyesha\n", encoding="utf-8")
    headers, rows, meta = read_csv(path)
    assert headers == ["name", "age"]
    assert rows[1] == ["Ayesha", ""]
    assert meta["delimiter"] == ";"
    assert meta["ragged_rows"] == 1


def test_read_csv_missing_file(tmp_path):
    with pytest.raises(DataCleanError):
        read_csv(tmp_path / "nope.csv")


def test_read_csv_empty_file(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("", encoding="utf-8")
    with pytest.raises(DataCleanError):
        read_csv(path)


def test_read_csv_header_only(tmp_path):
    path = tmp_path / "head.csv"
    path.write_text("name,age\n", encoding="utf-8")
    headers, rows, _ = read_csv(path)
    assert headers == ["name", "age"]
    assert rows == []
