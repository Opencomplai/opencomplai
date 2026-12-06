"""`opencomplai agents register`: JSON and CSV export, revisions via --previous."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from opencomplai_cli.main import app
from typer.testing import CliRunner

MANIFEST = (
    Path(__file__).resolve().parents[3]
    / "examples"
    / "uk-agentic-demo"
    / "after"
    / "system-manifest.json"
)


def _run(*args: str):
    return CliRunner().invoke(app, ["agents", "register", "-m", str(MANIFEST), *args])


def test_json_export_then_previous_keeps_revision(tmp_path: Path) -> None:
    first = _run()
    assert first.exit_code == 0, first.output
    reg = json.loads(first.stdout)
    assert reg["agents"][0]["id"] == "support-agent"
    assert reg["agents"][0]["revision"] == 1
    assert reg["agents"][0]["system_role"] == "unknown"
    prev = tmp_path / "register.json"
    prev.write_text(first.stdout, encoding="utf-8")
    again = _run("--previous", str(prev))
    assert json.loads(again.stdout) == reg


def test_csv_export_to_file(tmp_path: Path) -> None:
    out = tmp_path / "register.csv"
    res = _run("--format", "csv", "--output", str(out))
    assert res.exit_code == 0, res.output
    rows = list(csv.DictReader(io.StringIO(out.read_text(encoding="utf-8"))))
    assert rows[0]["id"] == "support-agent"
    assert rows[0]["kill_switch_mechanism"] == "halt_state"
    assert rows[0]["system_role"] == "unknown"
    assert list(rows[0])[-1] == "system_role"


def test_previous_that_is_not_a_register_exits_2(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text('{"schema": "x", "agents": []}', encoding="utf-8")
    res = _run("--previous", str(bad))
    assert res.exit_code == 2
