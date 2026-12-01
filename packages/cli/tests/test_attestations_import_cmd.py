"""`attestations import`: a CSV tracker into the manifest, all or nothing."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from opencomplai_cli.main import app
from opencomplai_core.models import SystemManifest
from typer.testing import CliRunner

runner = CliRunner()
HEAD = "requirement,framework,statement,attested_by,attested_at,valid_until,evidence\n"
_MANIFEST = {
    "system_id": "sys-1",
    "intended_purpose": "credit scoring",
    "compliance_target": "EU_AI_ACT",
    "high_risk_presumption": True,
    "commit_ref": "abc123",
    "training_data_description": "internal loan applications 2018-2024",
    "model_architecture": "gradient boosted trees",
    "operator_role": "provider",
}


@pytest.fixture(autouse=True)
def _cwd(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("system-manifest.json").write_text(json.dumps(_MANIFEST), encoding="utf-8")


def _run(csv_text: str, *extra: str):
    Path("t.csv").write_text(csv_text, encoding="utf-8")
    return runner.invoke(app, ["attestations", "import", "t.csv", *extra])


def _manifest() -> dict:
    return json.loads(Path("system-manifest.json").read_text(encoding="utf-8"))


def test_import_writes_valid_attestations_and_keeps_other_keys():
    res = _run(
        HEAD
        + "Art. 4,,Training given,a@x.eu,2026-01-02,2027-01-01,docs/t.pdf\n"
        + "Art. 20(1),NIS2,Governance approved,b@x.eu,2026-01-03,,\n"
    )
    assert res.exit_code == 0, res.output
    m = _manifest()
    assert m["system_id"] == "sys-1"
    eu = m["framework_inputs"]["EU_AI_ACT"]["attested"]["Art. 4"]
    assert eu["attested_by"] == "a@x.eu"
    assert eu["evidence"] == [{"kind": "file", "ref": "docs/t.pdf"}]
    assert "NIS2:Art. 20(1)" in m["framework_inputs"]["NIS2"]["attested"]
    SystemManifest.model_validate(m)


def test_any_problem_writes_nothing_and_names_the_line():
    before = Path("system-manifest.json").read_bytes()
    res = _run(HEAD + "Art. 4,,ok,a@x.eu,2026-01-02,,\nArt. 77,,s,a,2026-01-02,,\n")
    assert res.exit_code == 2
    assert "line 3" in res.output
    assert Path("system-manifest.json").read_bytes() == before


def test_duplicate_handling_against_the_manifest():
    row = HEAD + "Art. 4,,first,a@x.eu,2026-01-02,,\n"
    assert _run(row).exit_code == 0
    again = HEAD + "Art. 4,,second,a@x.eu,2026-02-02,,\n"
    assert _run(again).exit_code == 2
    assert _run(again, "--on-duplicate", "skip").exit_code == 0
    stmt = _manifest()["framework_inputs"]["EU_AI_ACT"]["attested"]["Art. 4"][
        "statement"
    ]
    assert stmt == "first"
    assert _run(again, "--on-duplicate", "replace").exit_code == 0
    stmt = _manifest()["framework_inputs"]["EU_AI_ACT"]["attested"]["Art. 4"][
        "statement"
    ]
    assert stmt == "second"


def test_dry_run_writes_nothing():
    before = Path("system-manifest.json").read_bytes()
    res = _run(HEAD + "Art. 4,,s,a@x.eu,2026-01-02,,\n", "--dry-run")
    assert res.exit_code == 0
    assert "Would import 1" in res.output
    assert Path("system-manifest.json").read_bytes() == before
