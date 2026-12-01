"""Agentic autonomy register: fields, versioning against a previous export, CSV."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

import pytest
from opencomplai_core.agent_register import (
    CSV_COLUMNS,
    REGISTER_SCHEMA,
    build_register,
    register_csv,
)
from opencomplai_core.models import SystemManifest

DEMO = Path(__file__).resolve().parents[3] / "examples" / "uk-agentic-demo"


def _manifest(**agent_updates) -> SystemManifest:
    data = json.loads((DEMO / "after" / "system-manifest.json").read_text("utf-8"))
    data["agent_inventory"]["agents"][0].update(agent_updates)
    return SystemManifest.model_validate(data)


def test_register_reads_the_declared_fields() -> None:
    reg = build_register(
        _manifest(
            purpose="Answers order questions and issues refunds",
            data_scope=["orders", "customer contact details"],
            human_checkpoints=["Refunds over the limit go to a team lead"],
        )
    )
    assert reg["schema"] == REGISTER_SCHEMA
    (a,) = reg["agents"]
    assert a["purpose"] == "Answers order questions and issues refunds"
    assert a["owner"] == {
        "business_role": "Head of Customer Operations",
        "technical_role": "Platform Engineering Lead",
    }
    assert a["accountable_senior_manager_role"] == "Chief Operating Officer"
    assert a["human_checkpoints"]["approval_gated_tools"] == ["refund_customer"]
    assert a["kill_switch"]["mechanism"] == "halt_state"
    assert a["revision"] == 1
    assert reg["removed"] == []


def test_not_declared_lists_what_is_still_open() -> None:
    (a,) = build_register(_manifest())["agents"]
    # the demo declares no purpose, data scope or limits
    assert set(a["not_declared"]) == {"purpose", "data_scope", "limits"}


def test_revision_follows_the_digest_against_a_previous_export() -> None:
    first = build_register(_manifest(purpose="v1"))
    same = build_register(_manifest(purpose="v1"), first)
    assert same["agents"][0]["revision"] == 1
    assert same["agents"][0]["digest"] == first["agents"][0]["digest"]
    changed = build_register(_manifest(purpose="v2"), same)
    assert changed["agents"][0]["revision"] == 2
    renamed = json.loads(json.dumps(changed))
    renamed["agents"][0]["id"] = "gone-agent"
    assert build_register(_manifest(purpose="v2"), renamed)["removed"] == ["gone-agent"]


def test_previous_must_be_a_register_export() -> None:
    with pytest.raises(ValueError, match="not an agent register export"):
        build_register(_manifest(), {"schema": "other", "agents": []})


def test_vendor_set_deployer_role_is_not_exported() -> None:
    data = json.loads((DEMO / "after" / "system-manifest.json").read_text("utf-8"))
    data["operator_role"] = "provider"
    (a,) = build_register(SystemManifest.model_validate(data))["agents"]
    assert a["accountable_senior_manager_role"] is None
    assert "accountable_senior_manager" in a["not_declared"]


def test_csv_has_one_row_per_agent_and_quotes_formulas() -> None:
    text = register_csv(build_register(_manifest(purpose="=HYPERLINK(1)")))
    rows = list(csv.DictReader(io.StringIO(text)))
    assert tuple(rows[0]) == CSV_COLUMNS
    assert len(rows) == 1
    assert rows[0]["purpose"] == "'=HYPERLINK(1)"
    assert rows[0]["accountable_senior_manager_role"] == "Chief Operating Officer"
