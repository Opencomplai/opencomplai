"""models[].hosting: validation, round trip, scan suggestions, report output."""

from __future__ import annotations

import json

import pytest
from opencomplai_core.agent_inventory import AgentInventory
from opencomplai_core.agent_report import (
    build_agent_report,
    render_agent_report_markdown,
)
from opencomplai_core.model_hosting import hosting_suggestions
from opencomplai_core.models import CorroborationReport, SystemManifest
from pydantic import ValidationError

_BASE = {
    "system_id": "sys-1",
    "intended_purpose": "support triage",
    "compliance_target": "EU_AI_ACT",
    "commit_ref": "abc123",
}


def _agent(*models: dict) -> dict:
    return {"id": "a1", "name": "A1", "models": list(models)}


def _inv(*models: dict) -> AgentInventory:
    return AgentInventory.model_validate({"agents": [_agent(*models)]})


def _manifest(*models: dict) -> SystemManifest:
    return SystemManifest(**_BASE, agent_inventory={"agents": [_agent(*models)]})


def _scan(*findings: tuple[str, str, str]) -> CorroborationReport:
    """findings: (signal_category, token_label, scope)."""
    evidence, items = [], []
    for n, (category, token, scope) in enumerate(findings):
        evidence.append(
            {
                "evidence_id": f"ev{n}",
                "evidence_kind": "import",
                "category": category,
                "token_hash": "h",
                "token_label": token,
                "locations": ["src/a.py:1"],
                "scope": scope,
                "reachability": "reachable_entrypoint",
                "detector_id": "d",
                "detector_version": "1",
                "redaction_level": "none",
                "rationale_code": "r",
                "confidence": 0.9,
            }
        )
        items.append(
            {
                "finding_id": f"f{n}",
                "signal_category": category,
                "evidence_ids": [f"ev{n}"],
                "locations": ["src/a.py:1"],
                "mapped_taxonomy": [],
                "strength": 1.0,
                "scope": scope,
                "reachability": "reachable_entrypoint",
                "confidence_rationale": [],
                "reviewer_prompt": "",
            }
        )
    return CorroborationReport.model_validate(
        {
            "scan_id": "s",
            "system_id": "sys-1",
            "commit_ref": "HEAD",
            "scanner_version": "0",
            "input_digest": "sha256:a",
            "config_hash": "sha256:b",
            "detector_versions": {},
            "declared_purpose": "x",
            "declared_categories": [],
            "evidence": evidence,
            "findings": items,
            "detected_categories": [],
            "discrepancies": [],
            "score_breakdown": {},
            "severity": "none",
            "feature_summary": {},
            "cache_summary": {},
            "skipped_paths": [],
            "limits_hit": [],
            "warnings": [],
            "detector_errors": [],
            "baseline_ref": None,
            "generated_at": "2026-07-11T00:00:00Z",
            "report_hash": "sha256:c",
        }
    )


_OPENAI = ("ai_sdk", "openai", "prod")
_OLLAMA = ("ml_framework", "ollama", "prod")


# --- the field ------------------------------------------------------------


@pytest.mark.parametrize("value", ["self_hosted", "private_cloud", "third_party_api"])
def test_hosting_values_round_trip(value):
    inv = _inv({"provider": "p", "model": "m", "hosting": value})
    assert inv.agents[0].models[0].hosting == value
    assert (
        json.loads(inv.model_dump_json())["agents"][0]["models"][0]["hosting"] == value
    )


def test_unknown_hosting_value_is_a_manifest_error():
    with pytest.raises(ValidationError):
        _inv({"provider": "p", "model": "m", "hosting": "on_prem"})


def test_unset_hosting_is_left_out_of_a_dump():
    inv = _inv({"provider": "p", "model": "m"})
    assert "hosting" not in json.loads(inv.model_dump_json())["agents"][0]["models"][0]


# --- scan suggestions -----------------------------------------------------


def test_vendor_sdk_suggests_third_party_api():
    rows = hosting_suggestions(
        _inv({"provider": "OpenAI", "model": "gpt-x"}), _scan(_OPENAI)
    )
    assert [(r["kind"], r["suggested"], r["declared"]) for r in rows] == [
        ("hosting_suggested", "third_party_api", None)
    ]


@pytest.mark.parametrize(
    ("token", "provider"),
    [
        ("ollama", "ollama"),
        ("vllm", "vLLM"),
        ("llama-cpp-python", "llama.cpp"),
        ("transformers", "transformers"),
    ],
)
def test_local_runtime_suggests_self_hosted(token, provider):
    rows = hosting_suggestions(
        _inv({"provider": provider, "model": "m"}),
        _scan(("ml_framework", token, "prod")),
    )
    assert [r["suggested"] for r in rows] == ["self_hosted"]


def test_declared_value_is_kept_and_reported_as_a_difference():
    inv = _inv({"provider": "ollama", "model": "m", "hosting": "private_cloud"})
    rows = hosting_suggestions(inv, _scan(_OLLAMA))
    assert [(r["kind"], r["declared"], r["suggested"]) for r in rows] == [
        ("hosting_differs", "private_cloud", "self_hosted")
    ]
    assert inv.agents[0].models[0].hosting == "private_cloud"


def test_matching_declared_value_gives_no_row():
    inv = _inv({"provider": "ollama", "model": "m", "hosting": "self_hosted"})
    assert hosting_suggestions(inv, _scan(_OLLAMA)) == []


def test_no_evidence_test_scope_or_cloud_host_gives_no_row():
    openai = {"provider": "OpenAI", "model": "gpt-x"}
    assert hosting_suggestions(_inv(openai), _scan()) == []
    assert hosting_suggestions(_inv(openai), _scan(("ai_sdk", "openai", "test"))) == []
    azure = {"provider": "azure-openai", "model": "gpt-x"}
    assert hosting_suggestions(_inv(azure), _scan(_OPENAI)) == []


@pytest.mark.parametrize(
    "token", ["litellm", "azure-ai-inference", "@azure-rest/ai-inference"]
)
def test_gateway_and_azure_sdks_get_no_suggestion(token):
    # LiteLLM is a proxy (the backend is unknown); Azure may be private or shared.
    for provider in ("litellm", "azure-ai-inference", "azure"):
        rows = hosting_suggestions(
            _inv({"provider": provider, "model": "m"}),
            _scan(("ai_sdk", token, "prod")),
        )
        assert rows == []


def test_unrelated_provider_gets_no_suggestion():
    inv = _inv({"provider": "acme-internal", "model": "m"})
    assert hosting_suggestions(inv, _scan(_OPENAI, _OLLAMA)) == []


# --- report ---------------------------------------------------------------


def test_report_lists_suggestion_without_a_finding():
    m = _manifest({"provider": "OpenAI", "model": "gpt-x"})
    report = build_agent_report(m, _scan(_OPENAI))
    assert not [f for f in report["findings"] if "hosting" in f["kind"]]
    assert report["hosting_suggestions"][0]["suggested"] == "third_party_api"
    md = render_agent_report_markdown(report)
    assert "## Model hosting suggestions" in md
    assert "A suggestion only" in md


def test_report_without_suggestions_is_unchanged():
    m = _manifest({"provider": "OpenAI", "model": "gpt-x"})
    assert "hosting_suggestions" not in build_agent_report(m)
    assert "hosting_suggestions" not in build_agent_report(m, _scan())


def test_inventory_shows_a_declared_value():
    m = _manifest({"provider": "ollama", "model": "m", "hosting": "self_hosted"})
    assert build_agent_report(m)["inventory"][0]["models"] == [
        "ollama/m (hosting: self_hosted)"
    ]
