"""`agents record-changes` and `agents state --as-of` (A016)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from opencomplai_cli.main import app
from typer.testing import CliRunner

runner = CliRunner()
_MANIFEST = {
    "system_id": "sys-1",
    "intended_purpose": "credit scoring",
    "compliance_target": "EU_AI_ACT",
    "high_risk_presumption": True,
    "commit_ref": "abc123",
    "training_data_description": "internal loan applications 2018-2024",
    "model_architecture": "gradient boosted trees",
    "operator_role": "provider",
    "agent_inventory": {
        "agents": [
            {
                "id": "agent-a1",
                "name": "planner",
                "tools": [{"name": "read-ledger", "kind": "function"}],
                "models": [{"provider": "OpenAI", "model": "gpt-x"}],
                "mandate": {"permitted_actions": ["tool:read-ledger"]},
            }
        ]
    },
}


@pytest.fixture(autouse=True)
def _env(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SIGNING_KEY_PRIVATE", raising=False)
    monkeypatch.setattr("opencomplai_cli.main._SIGNING_KEY", tmp_path / "no.key")
    _write(_MANIFEST)


def _write(manifest: dict) -> None:
    Path("system-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def _record(now: str):
    return runner.invoke(
        app, ["agents", "record-changes"], env={"OPENCOMPLAI_NOW": now}
    )


def test_record_then_as_of_returns_the_state_at_that_date():
    res = _record("2026-01-01T00:00:00+00:00")
    assert res.exit_code == 0, res.output
    assert "5 change(s) recorded" in res.output
    assert "0 change(s) recorded" in _record("2026-01-02T00:00:00+00:00").output

    changed = json.loads(json.dumps(_MANIFEST))
    changed["agent_inventory"]["agents"][0]["models"][0]["model"] = "gpt-y"
    _write(changed)
    assert "1 change(s) recorded" in _record("2026-03-01T00:00:00+00:00").output

    def model_on(day: str) -> str:
        out = runner.invoke(app, ["agents", "state", "--as-of", day])
        assert out.exit_code == 0, out.output
        agents = json.loads(out.stdout)["agents"]
        return agents["agent-a1"]["models"][0]["model"]

    assert model_on("2026-02-01") == "gpt-x"
    assert model_on("2026-03-02") == "gpt-y"


def test_state_refuses_a_tampered_ledger():
    _record("2026-01-01T00:00:00+00:00")
    led = Path("agent-change-ledger.jsonl")
    led.write_text(led.read_text().replace("gpt-x", "gpt-z"), encoding="utf-8")
    res = runner.invoke(app, ["agents", "state", "--as-of", "2026-02-01"])
    assert res.exit_code == 2
