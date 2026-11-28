import csv
import io
import json

from retention_deletion_lab.cli import main


def test_demo(capsys):
    assert main(["demo"]) == 0
    out = capsys.readouterr().out
    assert "DEMO PASS" in out and "Not legal advice" in out and "not legal advice" in out
    assert "k=1 (15 unique rows of 15)" in out and "k=5" in out


def test_run_json_out(tmp_path, capsys):
    assert main(["run", "lumen_retention_baseline", "--json", "--out", str(tmp_path / "r.json")]) == 0
    assert json.loads(capsys.readouterr().out)["assessment"]["verdict"] == "RETENTION GAPS"
    assert (tmp_path / "r.json").exists()


def test_plan_delete_kanon_schedule(tmp_path, capsys):
    assert main(["plan", "lumen_retention_baseline"]) == 0
    assert "dispose now" in capsys.readouterr().out
    assert main(["delete", "lumen_retention_remediated", "P1", "--unavailable", "ai_prompts", "--failures", "5"]) == 0
    out = capsys.readouterr().out
    assert "pending" in out and "in progress" in out
    assert main(["kanon", "lumen_retention_baseline"]) == 0
    assert json.loads(capsys.readouterr().out.splitlines()[0])["k"] == 1
    assert main(["schedule", "lumen_retention_remediated", "--out", str(tmp_path / "s.csv")]) == 0
    rows = list(csv.DictReader(io.StringIO((tmp_path / "s.csv").read_text())))
    assert len(rows) == 8 and rows[0]["job"] == "JOB-ACCT"
    assert main(["list"]) == 0 and "lumen_retention_remediated" in capsys.readouterr().out
    assert main(["gates"]) == 0 and "ai_retention" in capsys.readouterr().out


def test_errors(capsys):
    assert main(["run", "nope"]) == 2
    assert main(["delete", "lumen_retention_baseline", "P99"]) == 2
    assert "error:" in capsys.readouterr().err
