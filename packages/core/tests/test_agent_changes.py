"""Agent change ledger (A016): one signed entry per changed facet, and an as-of query."""

from __future__ import annotations

import copy

import pytest
from opencomplai_core.agent_changes import (
    diff,
    history,
    record_changes,
    state_as_of,
)
from opencomplai_core.models import SystemManifest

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
        {"name": "read-ledger", "kind": "function"},
    ],
    "models": [{"provider": "OpenAI", "model": "gpt-x"}],
    "mandate": {
        "permitted_actions": ["tool:approve-wire", "tool:read-ledger"],
        "limits": {"max_amount": 1000},
    },
    "guardrails": [{"kind": "output filter"}],
}


def _inv(agent=None):
    return SystemManifest(
        **_BASE, agent_inventory={"agents": [agent or _AGENT]}
    ).agent_inventory


def _edit(fn):
    a = copy.deepcopy(_AGENT)
    fn(a)
    return _inv(a)


def _facets(entries):
    return sorted((e["payload"]["kind"], e["payload"]["facet"]) for e in entries)


def test_first_run_adds_every_facet_and_second_run_writes_nothing(tmp_path):
    led = tmp_path / "l.jsonl"
    first = record_changes(led, "sys-1", _inv(), ts="2026-01-01T00:00:00+00:00")
    assert {e["payload"]["facet"] for e in first} == {
        "tools",
        "models",
        "permissions",
        "limits",
        "config",
    }
    assert record_changes(led, "sys-1", _inv(), ts="2026-01-02T00:00:00+00:00") == []


def test_each_kind_of_change_emits_its_own_facet(tmp_path):
    led = tmp_path / "l.jsonl"
    record_changes(led, "sys-1", _inv(), ts="2026-01-01T00:00:00+00:00")
    cases = {
        "models": lambda a: a["models"].append({"provider": "X", "model": "y"}),
        "tools": lambda a: a["tools"].pop(),
        "limits": lambda a: a["mandate"]["limits"].update(max_amount=5000),
        "permissions": lambda a: a["mandate"]["permitted_actions"].pop(),
        "config": lambda a: a["guardrails"].append({"kind": "pii"}),
    }
    for n, (facet, fn) in enumerate(cases.items(), start=2):
        got = record_changes(led, "sys-1", _edit(fn), ts=f"2026-01-0{n}T00:00:00+00:00")
        assert _facets(got) == [("changed", facet)]
        # revert so the next case differs from the base only in its own facet
        record_changes(led, "sys-1", _inv(), ts=f"2026-01-0{n}T12:00:00+00:00")


def test_reordering_is_not_a_change(tmp_path):
    led = tmp_path / "l.jsonl"
    record_changes(led, "sys-1", _inv(), ts="2026-01-01T00:00:00+00:00")
    shuffled = _edit(lambda a: a["tools"].reverse())
    assert record_changes(led, "sys-1", shuffled, ts="2026-01-02T00:00:00+00:00") == []


def test_as_of_rebuilds_state_on_any_date(tmp_path):
    led = tmp_path / "l.jsonl"
    record_changes(led, "sys-1", _inv(), ts="2026-01-01T00:00:00+00:00")
    bigger = _edit(lambda a: a["mandate"]["limits"].update(max_amount=5000))
    record_changes(led, "sys-1", bigger, ts="2026-03-01T00:00:00+00:00")
    assert state_as_of(led, "2025-12-31") == {}
    assert state_as_of(led, "2026-02-01")["agent-a1"]["limits"] == {"max_amount": 1000}
    assert state_as_of(led, "2026-03-01T00:00:00Z")["agent-a1"]["limits"] == {
        "max_amount": 5000
    }
    assert len(history(led, "agent-a1")) == 6


def test_removed_agent_leaves_the_state(tmp_path):
    led = tmp_path / "l.jsonl"
    record_changes(led, "sys-1", _inv(), ts="2026-01-01T00:00:00+00:00")
    other = _edit(lambda a: a.update(id="agent-b2", name="second"))
    got = record_changes(led, "sys-1", other, ts="2026-02-01T00:00:00+00:00")
    assert {e["payload"]["kind"] for e in got} == {"removed", "added"}
    assert set(state_as_of(led, "2026-02-02")) == {"agent-b2"}
    assert set(state_as_of(led, "2026-01-15")) == {"agent-a1"}


def test_tampered_ledger_is_refused_and_nothing_is_appended(tmp_path):
    led = tmp_path / "l.jsonl"
    record_changes(led, "sys-1", _inv(), ts="2026-01-01T00:00:00+00:00")
    led.write_text(led.read_text().replace("gpt-x", "gpt-y"), encoding="utf-8")
    before = led.read_bytes()
    with pytest.raises(ValueError, match="does not verify"):
        record_changes(
            led,
            "sys-1",
            _edit(lambda a: a["tools"].pop()),
            ts="2026-02-01T00:00:00+00:00",
        )
    with pytest.raises(ValueError, match="does not verify"):
        state_as_of(led, "2026-02-01")
    assert led.read_bytes() == before


def test_diff_is_pure_and_empty_for_equal_states():
    from opencomplai_core.agent_changes import current_state

    s = current_state(_inv())
    assert diff(s, s) == []
