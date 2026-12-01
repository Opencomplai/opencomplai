"""`opencomplai report` for an auditor: provenance + waivers in the HTML, and a CSV
export chosen by the `--output` extension (like `.pdf`)."""

from __future__ import annotations

import csv
import hashlib
import io
from pathlib import Path

import pytest
from opencomplai_cli.main import app
from typer.testing import CliRunner

runner = CliRunner()


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    result = runner.invoke(
        app,
        [
            "init",
            "--system-id",
            "audit-sys",
            "--intended-purpose",
            "credit scoring for loan applications",
        ],
    )
    assert result.exit_code == 0, result.output
    result = runner.invoke(app, ["check", "--with-gaps"])
    assert result.exit_code in (0, 1), result.output
    return tmp_path


def test_html_report_carries_the_manifest_digest_and_caveat(project: Path) -> None:
    result = runner.invoke(app, ["report", "--output", "report.html"])
    assert result.exit_code == 0, result.output
    doc = (project / "report.html").read_text(encoding="utf-8")
    manifest = (project / "system-manifest.json").read_bytes()
    digest = hashlib.sha256(manifest.replace(b"\r\n", b"\n")).hexdigest()
    prov = doc.split("<h2>Provenance</h2>")[1].split("<h2>")[0]
    assert f"Manifest SHA-256 (this file)</td><td>{digest}" in prov
    # `check` stamped the same manifest at scan time
    assert f"Manifest SHA-256 (at scan)</td><td>{digest}" in prov
    assert "Not an audit, certification or legal assessment" in doc
    assert "<h2>Waivers and attestations</h2>" in doc


def test_csv_output_by_extension(project: Path) -> None:
    result = runner.invoke(app, ["report", "--output", "rows.csv"])
    assert result.exit_code == 0, result.output
    raw = (project / "rows.csv").read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")  # BOM for Excel
    assert b"\r\n" in raw
    assert b"\r\r" not in raw
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    assert rows[0][:4] == ["framework", "requirement", "title", "status"]
    assert len(rows) > 5
    assert {"EU_AI_ACT"} == {r[0] for r in rows[1:]}
    assert {r[3] for r in rows[1:]} <= {
        "met",
        "partial",
        "unverified",
        "missing",
        "not_applicable",
        "excluded",
    }
    # same inputs, same bytes
    runner.invoke(app, ["report", "--output", "again.csv"])
    assert (project / "again.csv").read_bytes() == raw
