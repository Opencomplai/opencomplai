"""Human-oversight evidence records (A028): the AI cannot approve itself, and an
Art. 14 agent row reads Met only with complete review records."""

from __future__ import annotations

from pathlib import Path

import pytest
from opencomplai_core.agent_sources import agent_gap_status
from opencomplai_core.models import GapStatus, SystemManifest
from opencomplai_core.oversight_evidence import (
    RECORD_EVENT,
    coverage,
    gated_actions,
    load_coverage,
    record_problem,
)
from opencomplai_core.signed_log import SignedLog
from opencomplai_core.signing import SigningDomain

_BASE = {
    "system_id": "sys-1",
    "intended_purpose": "credit scoring",
    "compliance_target": "EU_AI_ACT",
    "high_risk_presumption": True,
    "commit_ref": "abc123",
    "training_data_description": "internal loan applications 2018-2024",
    "model_architecture": "gradient boosted trees",
    "operator_role": "provider",
}
_AGENT = {
    "id": "agent-a1",
    "name": "planner",
    "tools": [
        {"name": "approve-wire", "kind": "function", "requires_approval": True},
        {"name": "read-ledger", "kind": "function", "requires_approval": False},
    ],
    "models": [{"provider": "OpenAI", "model": "gpt-x"}],
    "mandate": {"permitted_actions": ["tool:approve-wire", "tool:read-ledger"]},
    "guardrails": [{"kind": "output filter"}],
    "logging": {"decision_log_ref": "logs/decisions.jsonl"},
}
_OVERSIGHT = {"roles": [{"role": "Officer", "can_intervene": True}]}
TS = "2026-03-01T10:00:00+00:00"


def _manifest() -> SystemManifest:
    return SystemManifest(
        **_BASE, agent_inventory={"agents": [_AGENT]}, human_oversight=_OVERSIGHT
    )


def _agent_log(path: Path, runs=("approve-wire", "approve-wire", "read-ledger")):
    log = SignedLog(path, SigningDomain.AGENT_LOG)
    return [
        log.append({"agent_id": "agent-a1", "tool": t, "outcome": "success"}, ts=TS)
        for t in runs
    ]


def _record(entry: dict, reviewer="alice@example.com", **kw) -> dict:
    return {
        "agent_id": "agent-a1",
        "entry_hash": entry["hash"],
        "action": "approve-wire",
        "reviewer": reviewer,
        "reviewed_at": TS,
        "decision": "approved",
        **kw,
    }


def test_only_successful_runs_of_gated_tools_are_in_scope(tmp_path):
    entries = _agent_log(tmp_path / "a.jsonl")
    inv = _manifest().agent_inventory
    assert set(gated_actions(entries, inv)) == {entries[0]["hash"], entries[1]["hash"]}


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"reviewer": "agent-a1"}, "self_review"),
        ({"reviewer": " Agent:AGENT-A1 "}, "self_review"),
        ({"reviewer": ""}, "missing_field"),
        ({"decision": "maybe"}, "bad_decision"),
        ({"reviewed_at": "yesterday"}, "bad_timestamp"),
        ({"action": "read-ledger"}, "unknown_action"),
        ({"entry_hash": "sha256:nope"}, "unknown_action"),
        ({}, None),
    ],
)
def test_record_problem_codes(tmp_path, change, code):
    entries = _agent_log(tmp_path / "a.jsonl")
    inv = _manifest().agent_inventory
    rec = {**_record(entries[0]), **change}
    assert record_problem(rec, inv, gated_actions(entries, inv)) == code


def test_reviewer_may_not_be_another_inventory_agent(tmp_path):
    two = {**_AGENT, "id": "agent-b2", "name": "second"}
    inv = SystemManifest(
        **_BASE, agent_inventory={"agents": [_AGENT, two]}
    ).agent_inventory
    entries = _agent_log(tmp_path / "a.jsonl")
    rec = _record(entries[0], reviewer="agent-b2")
    assert record_problem(rec, inv, gated_actions(entries, inv)) == "reviewer_is_agent"


def test_coverage_counts_and_refuses_self_review(tmp_path):
    entries = _agent_log(tmp_path / "a.jsonl")
    inv = _manifest().agent_inventory
    cov = coverage(
        [_record(entries[0]), _record(entries[1], reviewer="agent-a1")], entries, inv
    )
    assert (cov.gated_actions, cov.reviewed, cov.records) == (2, 1, 1)
    assert cov.invalid == ("self_review",)
    assert not cov.complete
    full = coverage([_record(e) for e in entries[:2]], entries, inv)
    assert full.complete


def test_no_gated_action_is_never_complete(tmp_path):
    entries = _agent_log(tmp_path / "a.jsonl", runs=("read-ledger",))
    assert not coverage([], entries, _manifest().agent_inventory).complete


def _logs(tmp_path, reviewers=("alice", "bob")):
    entries = _agent_log(tmp_path / "a.jsonl")
    ov = SignedLog(tmp_path / "o.json", SigningDomain.OVERSIGHT_LOG)
    for e, who in zip(entries[:2], reviewers, strict=False):
        ov.append({"event": RECORD_EVENT, **_record(e, reviewer=who)}, ts=TS)
    return tmp_path / "o.json", tmp_path / "a.jsonl"


def test_art14_row_reads_met_only_with_complete_records(tmp_path):
    manifest = _manifest()
    assert agent_gap_status("Art. 14", manifest, None).status == GapStatus.PARTIAL
    ov, ag = _logs(tmp_path)
    cov = load_coverage(ov, ag, manifest.agent_inventory)
    row = agent_gap_status("Art. 14", manifest, None, oversight=cov)
    assert row.status == GapStatus.MET
    assert "2 of 2" in row.rationale
    # other agent articles never read the records
    assert agent_gap_status("Art. 15", manifest, None, oversight=cov).status == (
        GapStatus.PARTIAL
    )
    (tmp_path / "x").mkdir()
    ov2, ag2 = _logs(tmp_path / "x", ("alice",))
    part = load_coverage(ov2, ag2, manifest.agent_inventory)
    assert agent_gap_status("Art. 14", manifest, None, oversight=part).status == (
        GapStatus.PARTIAL
    )


def test_incomplete_declaration_stays_missing_even_with_records(tmp_path):
    ov, ag = _logs(tmp_path)
    manifest = SystemManifest(
        **_BASE, agent_inventory={"agents": [_AGENT]}
    )  # no oversight role can intervene
    cov = load_coverage(ov, ag, manifest.agent_inventory)
    assert agent_gap_status("Art. 14", manifest, None, oversight=cov).status == (
        GapStatus.MISSING
    )


def test_broken_chain_is_never_met(tmp_path):
    ov, ag = _logs(tmp_path)
    ov.write_text(
        ov.read_text(encoding="utf-8").replace("alice", "mallory"), encoding="utf-8"
    )
    cov = load_coverage(ov, ag, _manifest().agent_inventory)
    assert cov is not None
    assert not cov.chains_ok
    row = agent_gap_status("Art. 14", _manifest(), None, oversight=cov)
    assert row.status == GapStatus.PARTIAL
    assert "chain did not verify" in row.rationale


def test_missing_log_gives_no_evidence(tmp_path):
    assert (
        load_coverage(tmp_path / "no", tmp_path / "no2", _manifest().agent_inventory)
        is None
    )
