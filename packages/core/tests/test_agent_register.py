"""Agentic autonomy register: fields, versioning against a previous export, CSV."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path

import pytest
from opencomplai_core.agent_register import (
    CSV_COLUMNS,
    REGISTER_SCHEMA,
    build_register,
    register_csv,
    system_role_from_roles,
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


FIXTURE_0_18_0 = Path(__file__).parent / "fixtures" / "agent_register_0_18_0.json"


@pytest.mark.parametrize(
    ("roles", "expected"),
    [
        (None, "unknown"),
        ([], "unknown"),
        (["unknown"], "unknown"),
        ([""], "unknown"),
        (["provider"], "provider"),
        (["PROVIDER"], "provider"),
        (["unknown", "provider"], "provider"),
        (["deployer"], "deployer"),
        (["both"], "mixed"),
        (["provider", "deployer"], "mixed"),
        (["provider", "both"], "mixed"),
        (["deployer", "both"], "mixed"),
        (["provider", "deployer", "unknown"], "mixed"),
    ],
)
def test_system_role_from_roles(roles: list[str] | None, expected: str) -> None:
    assert system_role_from_roles(roles) == expected


def test_json_and_csv_carry_system_role_as_the_last_csv_column() -> None:
    (a,) = build_register(_manifest())["agents"]
    assert a["system_role"] == "unknown"
    assert CSV_COLUMNS[-1] == "system_role"
    row = next(
        iter(csv.DictReader(io.StringIO(register_csv(build_register(_manifest())))))
    )
    assert row["system_role"] == "unknown"
    assert list(row)[-1] == "system_role"


def test_system_role_follows_the_manifest_operator_roles_like_r07() -> None:
    data = json.loads((DEMO / "after" / "system-manifest.json").read_text("utf-8"))
    data["operator_role"] = "provider"
    (a,) = build_register(SystemManifest.model_validate(data))["agents"]
    assert a["system_role"] == "provider"
    # R-07 / vendor rule: a provider-only manifest still blanks the deployer SM field
    assert a["accountable_senior_manager_role"] is None

    data["operator_role"] = "deployer"
    (a,) = build_register(SystemManifest.model_validate(data))["agents"]
    assert a["system_role"] == "deployer"
    assert a["accountable_senior_manager_role"] == "Chief Operating Officer"

    data["operator_role"] = "provider"
    data["operator_roles"] = ["provider", "deployer"]
    (a,) = build_register(SystemManifest.model_validate(data))["agents"]
    assert a["system_role"] == "mixed"
    assert a["accountable_senior_manager_role"] == "Chief Operating Officer"

    data["operator_role"] = "both"
    data["operator_roles"] = ["both"]
    (a,) = build_register(SystemManifest.model_validate(data))["agents"]
    assert a["system_role"] == "mixed"


def test_system_role_is_not_covered_by_the_digest() -> None:
    data = json.loads((DEMO / "after" / "system-manifest.json").read_text("utf-8"))
    data["operator_role"] = "provider"
    a = build_register(SystemManifest.model_validate(data))["agents"][0]
    assert a["system_role"] == "provider"
    view = {
        k: v for k, v in a.items() if k not in {"revision", "digest", "system_role"}
    }
    body = json.dumps(view, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    assert a["digest"] == hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]
    # Re-exporting a document that already carries system_role does not bump revision.
    again = build_register(
        SystemManifest.model_validate(data), {"schema": REGISTER_SCHEMA, "agents": [a]}
    )
    assert again["agents"][0]["digest"] == a["digest"]
    assert again["agents"][0]["revision"] == a["revision"]


@pytest.mark.parametrize("which", ["with", "without"])
def test_digests_and_revisions_match_a_recorded_0_18_0_export(which: str) -> None:
    """A register exported by the 0.18.0 wheel, re-exported now with --previous.

    Every digest equals the recorded one and no revision moves (the digest
    covers the 0.18.0 view).
    """
    rec = json.loads(FIXTURE_0_18_0.read_text(encoding="utf-8"))[which]
    manifest = SystemManifest.model_validate(rec["manifest"])
    old = rec["export_0_18_0"]
    now = build_register(manifest, old)
    assert [a["digest"] for a in now["agents"]] == [a["digest"] for a in old["agents"]]
    assert [a["revision"] for a in now["agents"]] == [
        a["revision"] for a in old["agents"]
    ]
    assert now["removed"] == []
    assert now["agents"][0]["digest"] in {"756be14c429c2fa4", "98db436d0dcf95ea"}
    assert [a["digest"] for a in build_register(manifest)["agents"]] == [
        a["digest"] for a in old["agents"]
    ]
    # Additive field is present now but was not on the recorded 0.18.0 export.
    assert now["agents"][0]["system_role"] in {
        "provider",
        "deployer",
        "mixed",
        "unknown",
    }
    assert "system_role" not in old["agents"][0]
