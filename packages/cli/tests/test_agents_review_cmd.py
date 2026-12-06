"""`agents review` and `gaps --oversight-evidence`: the AI cannot approve itself,
and the Art. 14 agent row reads Met only with complete signed review records."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from opencomplai_cli.main import app
from opencomplai_core.signed_log import SignedLog
from opencomplai_core.signing import SigningDomain
from typer.testing import CliRunner

runner = CliRunner()
TS = "2026-03-01T10:00:00+00:00"
_MANIFEST = {
    "system_id": "sys-1",
    "intended_purpose": "credit scoring",
    "compliance_target": "EU_AI_ACT",
    "high_risk_presumption": True,
    "commit_ref": "abc123",
    "training_data_description": "internal loan applications 2018-2024",
    "model_architecture": "gradient boosted trees",
    "operator_role": "provider",
    "human_oversight": {"roles": [{"role": "Officer", "can_intervene": True}]},
    "agent_inventory": {
        "agents": [
            {
                "id": "agent-a1",
                "name": "planner",
                "tools": [
                    {
                        "name": "approve-wire",
                        "kind": "function",
                        "requires_approval": True,
                    }
                ],
                "models": [{"provider": "OpenAI", "model": "gpt-x"}],
                "mandate": {"permitted_actions": ["tool:approve-wire"]},
                "guardrails": [{"kind": "output filter"}],
                "logging": {"decision_log_ref": "logs/decisions.jsonl"},
            }
        ]
    },
}


@pytest.fixture(autouse=True)
def _env(tmp_path: Path, monkeypatch):
    # The state dir sits beside the project, not in it: an oversight-log.json inside
    # the repository would also be found by the Art. 14 file probe.
    proj = tmp_path / "proj"
    proj.mkdir()
    tmp_path = proj
    monkeypatch.setenv("OPENCOMPLAI_STATE_DIR", str(proj.parent / "state"))
    monkeypatch.setenv("OPENCOMPLAI_NOW", TS)
    monkeypatch.delenv("SIGNING_KEY_PRIVATE", raising=False)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("opencomplai_cli.main._SIGNING_KEY", tmp_path / "no.key")
    (tmp_path / "system-manifest.json").write_text(
        json.dumps(_MANIFEST), encoding="utf-8"
    )
    log = SignedLog(tmp_path / "agent-log.jsonl", SigningDomain.AGENT_LOG)
    for _ in range(2):
        log.append(
            {"agent_id": "agent-a1", "tool": "approve-wire", "outcome": "success"},
            ts=TS,
        )


def _review(seq: int, reviewer: str, decision: str = "approved"):
    return runner.invoke(
        app,
        [
            "agents",
            "review",
            "--seq",
            str(seq),
            "--reviewer",
            reviewer,
            "--decision",
            decision,
        ],
    )


def _art14_status() -> str:
    res = runner.invoke(
        app,
        ["gaps", "--target", "EU_AI_ACT", "--oversight-evidence", "--output", "json"],
    )
    rows = json.loads(res.stdout)["payload"]["articles"]
    return next(r["status"] for r in rows if r["article"] == "Art. 14")


def test_agent_cannot_review_itself():
    res = _review(1, "agent-a1")
    assert res.exit_code == 2
    assert "self_review" in res.output


def test_unknown_entry_and_bad_decision_are_refused():
    assert _review(9, "alice").exit_code == 2
    res = _review(1, "alice", "maybe")
    assert res.exit_code == 2
    assert "bad_decision" in res.output


def test_row_reads_met_only_after_every_gated_action_is_reviewed():
    assert _art14_status() == "partial"
    assert _review(1, "alice@example.com").exit_code == 0
    assert _art14_status() == "partial"
    assert _review(2, "bob@example.com", "rejected").exit_code == 0
    assert _art14_status() == "met"


def test_flag_is_off_by_default():
    _review(1, "alice")
    _review(2, "alice")
    res = runner.invoke(app, ["gaps", "--target", "EU_AI_ACT", "--output", "json"])
    rows = json.loads(res.stdout)["payload"]["articles"]
    assert next(r["status"] for r in rows if r["article"] == "Art. 14") == "partial"


def test_reviewer_help_warns_against_personal_data():
    """R-13: --reviewer is free text in the signed oversight log; the help says so. Existing
    values are not rejected (see the alice@example.com case above): help text only."""
    res = runner.invoke(app, ["agents", "review", "--help"], env={"COLUMNS": "200"})
    assert res.exit_code == 0
    text = " ".join(res.output.split())
    assert "personal data" in text
    assert "signed oversight log" in text
