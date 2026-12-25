import json

from dataclean.cleaner import clean_dataset
from dataclean.profiler import profile_dataset
from dataclean.report import (build_html_report, format_clean_text,
                              format_profile_text, write_html_report,
                              write_json_report)

HEADERS = ["name", "age"]
ROWS = [["Ali", "21"], ["Ayesha", "22"], ["<script>", ""]]


def test_format_profile_text():
    text = format_profile_text(profile_dataset(HEADERS, ROWS))
    assert "Dataset profile" in text
    assert "Rows: 3" in text
    assert "age  [int]" in text


def test_format_clean_text():
    summary = clean_dataset(["Phone"], [["12345"]]).summary()
    text = format_clean_text(summary)
    assert "Clean report" in text
    assert "Flagged phone numbers" in text
    assert "12345" in text


def test_write_json_report(tmp_path):
    path = tmp_path / "sub" / "report.json"
    write_json_report(path, {"rows": 3})
    assert json.loads(path.read_text(encoding="utf-8")) == {"rows": 3}


def test_html_report_is_standalone_and_escaped():
    profile = profile_dataset(HEADERS, ROWS)
    page = build_html_report(profile, title="My <Report>")
    assert page.startswith("<!DOCTYPE html>")
    assert "<style>" in page
    assert "<script>" not in page  # cell content is escaped, not injected
    assert "&lt;script&gt;" in page
    assert "My &lt;Report&gt;" in page


def test_html_report_with_clean_summary(tmp_path):
    result = clean_dataset(["Phone"], [["0321-1234567"], ["12345"]])
    path = tmp_path / "report.html"
    write_html_report(path, result.after, clean_summary=result.summary())
    page = path.read_text(encoding="utf-8")
    assert "Cleaning summary" in page
    assert "Flagged phone numbers" in page
