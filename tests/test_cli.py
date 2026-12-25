import csv
import json
import subprocess
import sys

import pytest

from dataclean.cli import main


def test_profile_command(sample_csv, capsys):
    assert main(["profile", str(sample_csv)]) == 0
    out = capsys.readouterr().out
    assert "Dataset profile" in out
    assert "Age" in out


def test_profile_json_and_html_outputs(sample_csv, tmp_path, capsys):
    json_path = tmp_path / "p.json"
    html_path = tmp_path / "p.html"
    assert main(["profile", str(sample_csv), "--json", str(json_path),
                 "--html", str(html_path)]) == 0
    assert json.loads(json_path.read_text())["rows"] == 3
    assert "<!DOCTYPE html>" in html_path.read_text()


def test_clean_command_writes_csv_and_report(sample_csv, tmp_path, capsys):
    output = tmp_path / "cleaned.csv"
    report = tmp_path / "report.json"
    assert main(["clean", str(sample_csv), "-o", str(output),
                 "--report", str(report), "--snake-case",
                 "--fill", "median"]) == 0
    rows = list(csv.reader(output.open()))
    assert rows[0] == ["full_name", "city", "age", "phone", "joined_date"]
    assert len(rows) == 3  # header + 2 people, duplicate removed
    assert rows[1][3] == "+92 321 1234567"
    summary = json.loads(report.read_text())["summary"]
    assert summary["rows_before"] == 3
    assert summary["rows_after"] == 2
    assert "Clean report" in capsys.readouterr().out


def test_clean_dry_run_writes_nothing(sample_csv, tmp_path, capsys):
    output = tmp_path / "cleaned.csv"
    assert main(["clean", str(sample_csv), "-o", str(output),
                 "--dry-run"]) == 0
    assert not output.exists()
    assert "Dry run" in capsys.readouterr().out


def test_clean_quiet_and_verbose(sample_csv, tmp_path, capsys):
    output = tmp_path / "cleaned.csv"
    assert main(["clean", str(sample_csv), "-o", str(output), "-q"]) == 0
    assert capsys.readouterr().out == ""
    assert main(["clean", str(sample_csv), "-o", str(output), "-v"]) == 0
    assert "Dataset profile" in capsys.readouterr().out


def test_clean_with_config_file(sample_csv, tmp_path):
    recipe = tmp_path / "recipe.json"
    recipe.write_text(json.dumps(
        {"snake_case_headers": True, "fill_missing": "mode"}))
    output = tmp_path / "cleaned.csv"
    assert main(["clean", str(sample_csv), "-o", str(output),
                 "--config", str(recipe)]) == 0
    assert list(csv.reader(output.open()))[0][0] == "full_name"


def test_report_command_stdout_json(sample_csv, capsys):
    assert main(["report", str(sample_csv)]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["columns"] == 5


def test_missing_file_exit_code(tmp_path, capsys):
    assert main(["profile", str(tmp_path / "nope.csv")]) == 1
    assert "Error:" in capsys.readouterr().err


def test_empty_csv_exit_code(tmp_path, capsys):
    empty = tmp_path / "empty.csv"
    empty.write_text("")
    assert main(["clean", str(empty)]) == 1
    assert "empty" in capsys.readouterr().err.lower()


def test_no_command_shows_help(capsys):
    assert main([]) == 2
    assert "usage:" in capsys.readouterr().out


def test_bad_flag_is_usage_error(sample_csv):
    with pytest.raises(SystemExit) as excinfo:
        main(["profile", str(sample_csv), "--nonsense"])
    assert excinfo.value.code == 2


def test_module_entry_point(sample_csv):
    result = subprocess.run(
        [sys.executable, "-m", "dataclean", "profile", str(sample_csv)],
        capture_output=True, text=True, timeout=30)
    assert result.returncode == 0
    assert "Dataset profile" in result.stdout
