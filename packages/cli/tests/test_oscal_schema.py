"""`generate oscal` output against the official NIST OSCAL 1.1.2 JSON schema."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from jsonschema import Draft7Validator
from opencomplai_cli import main
from opencomplai_core.frameworks import FRAMEWORKS
from opencomplai_core.oscal_export import OSCAL_VERSION, build_assessment_results
from typer.testing import CliRunner

_SCHEMA = (
    Path(__file__).parent
    / "fixtures"
    / "oscal"
    / "oscal_assessment-results_schema.json"
)
# Python's `re` has no \p{..}, and its `$` also matches before a final newline.
_VALIDATOR = Draft7Validator(
    json.loads(
        _SCHEMA.read_text(encoding="utf-8")
        .replace(r"\\p{L}", r"[^\\W\\d_]")
        .replace(r"\\p{N}", r"\\d")
        .replace('$"', r'\\Z"')
    )
)
_PACKS = [fw for fw in FRAMEWORKS if fw != "EU_AI_ACT"]


def _assert_valid(document: dict) -> dict:
    errors = [
        f"{'/'.join(map(str, e.absolute_path))}: {e.message[:200]}"
        for e in _VALIDATOR.iter_errors(document)
    ]
    assert errors == []
    return document["assessment-results"]


@pytest.fixture
def export(tmp_path, monkeypatch):
    """Run `init`, `check --with-gaps` and `generate oscal`; return both documents."""
    for var in (
        "OPENCOMPLAI_API_URL",
        "OPENCOMPLAI_VAULT_URL",
        "OPENCOMPLAI_RISK_ENGINE_URL",
        "OPENCOMPLAI_DASHBOARD_URL",
        "OPENCOMPLAI_API_KEY",
        "SIGNING_KEY_PRIVATE",
    ):
        monkeypatch.delenv(var, raising=False)
    home = tmp_path / "home"
    monkeypatch.setenv("OPENCOMPLAI_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setattr(main, "_OPENCOMPLAI_DIR", home)
    monkeypatch.setattr(main, "_CONFIG_FILE", home / "config.yaml")
    monkeypatch.setattr(main, "_SIGNING_KEY", home / "signing.key")
    monkeypatch.setattr(main, "_SIGNING_PUB", home / "signing.pub")

    def run(*args: str, **manifest_fields: object) -> tuple[dict, dict]:
        manifest = {
            "system_id": "oscal-sys",
            "intended_purpose": "customer support chatbot for an online shop",
            **manifest_fields,
        }
        runner = CliRunner()
        init = runner.invoke(
            main.app,
            ["init", "--system-id", "oscal-sys", "--intended-purpose", "a chatbot"],
        )
        assert init.exit_code == 0, init.output
        Path("system-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        check = runner.invoke(main.app, ["check", "--with-gaps", *args])
        artifact = Path("compliance-artifact.json")
        assert artifact.is_file(), check.output
        done = runner.invoke(
            main.app, ["generate", "oscal", str(artifact), "--out", "o.json"]
        )
        assert done.exit_code == 0, done.output
        return (
            json.loads(artifact.read_text(encoding="utf-8")),
            json.loads(Path("o.json").read_text(encoding="utf-8")),
        )

    return run


def _targets(*keys: str) -> list[str]:
    return [arg for key in keys for arg in ("--target", key)]


def test_the_schema_is_the_declared_version_and_is_enforced() -> None:
    assert f"/oscal/{OSCAL_VERSION}/" in _VALIDATOR.schema["$id"]
    Draft7Validator.check_schema(_VALIDATOR.schema)
    assert not _VALIDATOR.is_valid({"assessment-results": {}})


@pytest.mark.parametrize("sign", ["--sign", "--no-sign"])
def test_eu_only_export(export, sign: str) -> None:
    artifact, document = export(*_targets("EU_AI_ACT"), sign)
    assert bool(artifact.get("signature")) is (sign == "--sign")
    assert len(_assert_valid(document)["results"]) == 1


@pytest.mark.parametrize("sign", ["--sign", "--no-sign"])
def test_every_pack_in_one_export(export, sign: str) -> None:
    artifact, document = export(*_targets("EU_AI_ACT", *_PACKS), sign)
    results = _assert_valid(document)["results"]
    assert bool(artifact.get("signature")) is (sign == "--sign")
    # One result per framework, the EU AI Act once and first.
    assert len(results) == 1 + len(_PACKS)
    assert results[0]["title"] == "EU AI Act assessment"
    ids = [r["uuid"] for r in results]
    ids += [f["uuid"] for r in results for f in r.get("findings", [])]
    assert len(set(ids)) == len(ids)
    # Every row of every pack is a finding or an excluded control, never both,
    # and no two rows of a framework share a control id.
    for result, key in zip(results[1:], sorted(_PACKS), strict=True):
        entry = artifact["framework_reports"][key]
        selection = result["reviewed-controls"]["control-selections"][0]
        listed = [
            c["control-id"]
            for part in ("include-controls", "exclude-controls")
            for c in selection.get(part, [])
        ]
        left_out = {**entry["report"].get("not_applicable", {}), **entry["excluded"]}
        rows = len(entry["report"]["articles"]) + len(left_out)
        assert len(set(listed)) == len(listed) == rows > 0, key


def test_one_framework_without_the_eu_ai_act(export) -> None:
    artifact, document = export(
        *_targets("ISO_IEC_42001"),
        compliance_targets=["ISO_IEC_42001"],
    )
    assert artifact.get("gap_report") is None
    results = _assert_valid(document)["results"]
    assert [r["title"] for r in results] == [
        f"{artifact['framework_reports']['ISO_IEC_42001']['label']} assessment"
    ]


def _artifact(articles: list[dict], **extra: object) -> dict:
    return {
        "system_id": "s",
        "commit_ref": "c",
        "timestamp": "2026-01-02T03:04:05+02:00",
        "gap_report": {"articles": articles, **extra},
    }


def test_empty_result_is_valid() -> None:
    doc = _assert_valid(build_assessment_results(_artifact([])))
    assert "findings" not in doc["results"][0]


def test_all_rows_excluded_is_valid_and_keeps_the_reasons() -> None:
    doc = _assert_valid(
        build_assessment_results(
            _artifact([], not_applicable={"Art. 50": "No user-facing part."})
        )
    )
    selection = doc["results"][0]["reviewed-controls"]["control-selections"][0]
    assert selection["exclude-controls"] == [{"control-id": "art-50"}]
    assert "Art. 50: No user-facing part." in selection["remarks"]


def test_free_text_in_a_row_stays_valid() -> None:
    row = {"article": "Art. 9", "status": "met", "source": "attestation"}
    doc = _assert_valid(
        build_assessment_results(
            _artifact(
                [
                    {
                        **row,
                        "evidence_ref": " line one\nline two ",
                        "rationale": "a\nb",
                    },
                    {**row, "article": "Art. 10", "evidence_ref": "  "},
                ]
            )
        )
    )
    values = [
        {p["name"]: p["value"] for p in f["props"]}.get("evidence-ref")
        for f in doc["results"][0]["findings"]
    ]
    assert values == ["line one line two", None]


def test_the_plan_reference_resolves_in_the_document() -> None:
    doc = _assert_valid(build_assessment_results(_artifact([])))
    resources = {r["uuid"] for r in doc["back-matter"]["resources"]}
    assert re.fullmatch(r"#[0-9a-f-]{36}", doc["import-ap"]["href"])
    assert doc["import-ap"]["href"][1:] in resources


@pytest.mark.parametrize("stamp", [None, "", "yesterday", "2026-01-02T03:04:05"])
def test_no_usable_timestamp_is_refused(stamp: str | None) -> None:
    with pytest.raises(ValueError, match="no timestamp"):
        build_assessment_results({**_artifact([]), "timestamp": stamp})
