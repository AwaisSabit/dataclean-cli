import pytest

from dataclean import rules


def test_trim_whitespace():
    _, rows, changed = rules.trim_whitespace(
        ["name"], [["  Ali   Khan "], ["Ayesha"]])
    assert rows == [["Ali Khan"], ["Ayesha"]]
    assert changed == 1


def test_remove_empty_rows_and_columns():
    headers, rows, changed = rules.remove_empty_rows(
        ["a", "b"], [["1", "2"], ["", ""], ["3", ""]])
    assert rows == [["1", "2"], ["3", ""]]
    assert changed == 1
    headers, rows, changed = rules.remove_empty_columns(
        ["a", "empty"], [["1", ""], ["2", "NA"]])
    assert headers == ["a"]
    assert changed == 1


def test_dedupe_rows_keeps_first():
    _, rows, changed = rules.dedupe_rows(
        ["a"], [["x"], ["y"], ["x"], ["x"]])
    assert rows == [["x"], ["y"]]
    assert changed == 2


def test_rename_headers_snake_case():
    headers, _, changed = rules.rename_headers_snake_case(
        ["Full Name", "Age", "Full Name"], [])
    assert headers == ["full_name", "age", "full_name_2"]
    assert changed == 3


def test_normalise_case_text_only():
    _, rows, changed = rules.normalise_case(
        ["city", "age"], [["LAHORE", "21"], ["Karachi", "22"]], mode="lower")
    assert rows == [["lahore", "21"], ["karachi", "22"]]
    assert changed == 2


def test_normalise_case_bad_mode():
    with pytest.raises(ValueError):
        rules.normalise_case(["a"], [["x"]], mode="shout")


def test_fill_missing_mean_median_mode():
    _, rows, changed = rules.fill_missing(
        ["age"], [["10"], ["20"], [""]], strategy="mean")
    assert rows[2] == ["15"] and changed == 1
    _, rows, _ = rules.fill_missing(
        ["age"], [["10"], ["20"], ["30"], [""]], strategy="median")
    assert rows[3] == ["20"]
    _, rows, _ = rules.fill_missing(
        ["city"], [["Lahore"], ["Lahore"], ["Karachi"], [""]], strategy="mode")
    assert rows[3] == ["Lahore"]


def test_fill_missing_constant_and_drop():
    _, rows, changed = rules.fill_missing(
        ["city"], [[""], ["Lahore"]], strategy="constant", constant="Unknown")
    assert rows[0] == ["Unknown"] and changed == 1
    _, rows, changed = rules.fill_missing(
        ["city", "age"], [["Lahore", ""], ["Karachi", "22"]], strategy="drop")
    assert rows == [["Karachi", "22"]] and changed == 1


def test_fill_missing_mean_skips_text():
    _, rows, changed = rules.fill_missing(
        ["city"], [["Lahore"], [""]], strategy="mean")
    assert rows[1] == [""] and changed == 0


def test_fill_missing_bad_strategy():
    with pytest.raises(ValueError):
        rules.fill_missing(["a"], [["1"]], strategy="guess")


def test_normalise_dates_to_iso():
    _, rows, changed = rules.normalise_dates(
        ["Joined Date", "name"],
        [["12/01/2026", "Ali"], ["03 Feb 2026", "Ayesha"],
         ["2026-03-01", "Bilal"], ["someday", "Fatima"]])
    assert [r[0] for r in rows] == \
        ["2026-01-12", "2026-02-03", "2026-03-01", "someday"]
    assert changed == 2


@pytest.mark.parametrize("raw,expected", [
    ("0321-1234567", "+92 321 1234567"),
    ("0300 5551234", "+92 300 5551234"),
    ("923451234567", "+92 345 1234567"),
    ("+92 333 9876543", "+92 333 9876543"),
    ("3211234567", "+92 321 1234567"),
    ("+1 202 555 0147", "+12025550147"),
])
def test_normalise_phone_formats(raw, expected):
    value, flagged = rules.normalise_phone(raw)
    assert value == expected
    assert flagged is False


@pytest.mark.parametrize("raw", ["12345", "042-35781234", "call me"])
def test_normalise_phone_ambiguous_flagged(raw):
    value, flagged = rules.normalise_phone(raw)
    assert value == raw
    assert flagged is True


def test_normalise_phones_column_and_flags():
    _, rows, changed, flagged = rules.normalise_phones(
        ["Phone", "name"], [["0321-1234567", "Ali"], ["12345", "Ayesha"]])
    assert rows[0][0] == "+92 321 1234567"
    assert changed == 1
    assert flagged == [{"column": "Phone", "value": "12345"}]


def test_rules_do_not_mutate_input():
    rows = [["  Ali "]]
    rules.trim_whitespace(["name"], rows)
    assert rows == [["  Ali "]]
