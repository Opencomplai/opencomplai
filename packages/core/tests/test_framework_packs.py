"""Conformance tests for the framework pack registry.

Every registered pack, plus the test-only FIXTURE pack, must be well formed:
exactly one of requirements/derive, prefixed ids outside the EU AI Act,
known source kinds and refs, and a stable data_version. Also covers the
registry helpers framework_of and resolve_targets.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from opencomplai_core.agent_sources import AGENT_SOURCE_REF
from opencomplai_core.applicability import declared_scope_keys
from opencomplai_core.compliance_checker.catalog import load_obligations
from opencomplai_core.evaluators.registry import EVALUATOR_REGISTRY
from opencomplai_core.frameworks import (
    EU_AI_ACT,
    FRAMEWORKS,
    FrameworkPack,
    data_version,
    framework_of,
    load_requirements_map,
    resolve_targets,
)
from opencomplai_core.gap_probes import _PROBE_PATTERNS, STUB_SOURCE_REFS, probe_exists
from opencomplai_core.gap_report import build_gap_report
from opencomplai_core.manifest_sources import MANIFEST_SOURCE_REFS
from opencomplai_core.models import (
    ArticleGapSource,
    FrameworkScope,
    SignalCategory,
    SystemManifest,
)
from opencomplai_core.rules import RULE_REGISTRY
from opencomplai_core.uk_agentic import UK_AGENTIC_SOURCE_REF

FIXTURE_REQUIREMENTS = (
    Path(__file__).parent / "fixtures" / "framework_pack" / "requirements.json"
)
FIXTURE_PACK = FrameworkPack(
    "FIXTURE", "Fixture framework", requirements=FIXTURE_REQUIREMENTS
)

ALL_PACKS = [*FRAMEWORKS.values(), FIXTURE_PACK]

EU_ONLY_KINDS = {"rule", "obligation"}
# The only EU AI Act articles that take an attestation (ADR-framework-packs 2026-11c).
EU_ATTESTABLE = {"Art. 4", "Art. 20"}
NATIVE_KINDS = {"artifact", "attestation", "scan", "evaluator", "manifest", "record"}
ROLES = {"supporting", "corroborating"}
CORROBORATING_KINDS = {"artifact", "evaluator", "scan", "manifest"}


def _known_refs() -> dict[str, set[str]]:
    return {
        "artifact": set(_PROBE_PATTERNS) | STUB_SOURCE_REFS["artifact"],
        "scan": {c.value for c in SignalCategory},
        "evaluator": {e.evaluator_id for e in EVALUATOR_REGISTRY},
        "rule": {r.rule_id for r in RULE_REGISTRY},
        "obligation": set(load_obligations()),
        "record": {"art_6_3_exemption_record"},
        "manifest": set(STUB_SOURCE_REFS["manifest"])
        | MANIFEST_SOURCE_REFS
        | {AGENT_SOURCE_REF, UK_AGENTIC_SOURCE_REF},
    }


def test_agent_ref_is_not_a_stub():
    assert AGENT_SOURCE_REF not in STUB_SOURCE_REFS["manifest"]
    assert AGENT_SOURCE_REF not in MANIFEST_SOURCE_REFS


def test_manifest_refs_do_not_overlap_stub_refs():
    assert not (MANIFEST_SOURCE_REFS & STUB_SOURCE_REFS["manifest"])


def test_manifest_is_a_known_source_kind():
    assert ArticleGapSource("manifest") is ArticleGapSource.MANIFEST
    assert "manifest" in NATIVE_KINDS


@pytest.mark.parametrize("pack", ALL_PACKS, ids=lambda p: p.id)
def test_pack_is_native_or_derived_not_both(pack: FrameworkPack):
    native = pack.requirements is not None or pack.requirements_data is not None
    if pack.hybrid:
        # A hybrid pack is native and keeps the EU re-projection as its crosswalk.
        assert native
        assert pack.derive is not None
    else:
        assert native != (pack.derive is not None)
    assert not (pack.requirements is not None and pack.requirements_data is not None)
    assert pack.label.strip()


def test_registry_keys_match_pack_ids():
    assert all(key == pack.id for key, pack in FRAMEWORKS.items())
    assert FRAMEWORKS[EU_AI_ACT].disclaimer_ref == "DISCLAIMER_V1"
    assert FRAMEWORKS["NIST_AI_RMF"].disclaimer_ref == "DISCLAIMER_V2"
    assert "ISO_IEC_42001" in FRAMEWORKS
    assert FRAMEWORKS["ISO_IEC_42001"].disclaimer_ref == "DISCLAIMER_V2"
    assert FRAMEWORKS["ISO_IEC_42001"].requirements is not None


@pytest.mark.parametrize(
    "pack", [p for p in ALL_PACKS if p.requirements is not None], ids=lambda p: p.id
)
def test_native_requirements_are_well_formed(pack: FrameworkPack):
    requirements = load_requirements_map(pack.requirements)
    assert requirements
    known = _known_refs()
    is_eu = pack.id == EU_AI_ACT
    for rid, config in requirements.items():
        if is_eu:
            assert ":" not in rid
        else:
            assert rid.startswith(f"{pack.id}:")
            assert len(rid) > len(pack.id) + 1
            assert isinstance(config["title"], str)
            assert config["title"].strip()
            ttl = config["default_ttl_days"]
            assert ttl is None or (isinstance(ttl, int) and ttl > 0)
            assert config["sources"], f"{rid} has no sources"
        for source in config["sources"]:
            kind, ref = source["kind"], source["ref"]
            allowed = NATIVE_KINDS | EU_ONLY_KINDS if is_eu else NATIVE_KINDS
            if pack.hybrid:
                allowed = allowed | {"crosswalk"}
            assert kind in allowed, f"{rid}: kind {kind!r}"
            if is_eu and kind == "attestation":
                assert rid in EU_ATTESTABLE, rid
            if "role" in source:
                role = source["role"]
                assert role in ROLES, f"{rid}: role {role!r}"
                if role == "corroborating":
                    assert kind in CORROBORATING_KINDS, f"{rid}: {kind!r}"
                else:
                    # Supporting evidence: only an artifact probe.
                    assert kind == "artifact", rid
                # Never the sole source: a deciding source sits beside it.
                assert any("role" not in s for s in config["sources"]), rid
            if kind in ("attestation", "crosswalk"):
                # Looked up by the requirement's own id.
                assert ref == rid
            else:
                assert ref in known[kind] or (
                    kind == "artifact" and probe_exists(ref)
                ), f"{rid}: unknown {kind} ref {ref!r}"


def test_an_unknown_artifact_ref_is_not_accepted():
    assert not probe_exists("no_such_probe.x#1")


def test_the_eu_rows_that_take_an_attestation_are_exactly_the_listed_ones():
    eu = load_requirements_map(FRAMEWORKS[EU_AI_ACT].requirements)
    taking = {
        rid
        for rid, config in eu.items()
        if any(s["kind"] == "attestation" for s in config["sources"])
    }
    assert taking == EU_ATTESTABLE
    for rid in taking:
        # Art. 4 and Art. 20 are decided by an attestation alone, and go stale after a year.
        assert [s["kind"] for s in eu[rid]["sources"]] == ["attestation"]
        assert eu[rid]["default_ttl_days"] == 365


@pytest.mark.parametrize(
    "pack", [p for p in ALL_PACKS if p.requirements is not None], ids=lambda p: p.id
)
def test_scope_out_uses_only_known_answers(pack: FrameworkPack):
    known = set(declared_scope_keys(pack.id))
    assert set(FrameworkScope.model_fields) <= known
    for rid, config in load_requirements_map(pack.requirements).items():
        groups = config.get("scope_out", [])
        assert isinstance(groups, list), rid
        for group in groups:
            assert isinstance(group, list), rid
            assert group, f"{rid}: empty scope_out group"
            assert set(group) <= known, f"{rid}: unknown scope answer in {group}"
            assert len(set(group)) == len(group), f"{rid}: repeated answer in {group}"


@pytest.mark.parametrize(
    "pack", [p for p in ALL_PACKS if p.derive is not None], ids=lambda p: p.id
)
def test_derived_rows_are_prefixed(pack: FrameworkPack):
    derived = pack.derive(build_gap_report("sys", "HEAD"))
    assert derived.articles
    assert all(row.article.startswith(f"{pack.id}:") for row in derived.articles)
    assert len({row.article for row in derived.articles}) == len(derived.articles)
    assert all(path.is_file() for path in pack.data_files)


@pytest.mark.parametrize("pack", ALL_PACKS, ids=lambda p: p.id)
def test_data_version_is_a_stable_short_hash(pack: FrameworkPack):
    version = data_version(pack)
    assert version == data_version(pack)
    assert re.fullmatch(r"[0-9a-f]{12}", version)


def test_data_version_ignores_line_endings_and_changes_with_content(tmp_path: Path):
    text = FIXTURE_REQUIREMENTS.read_text(encoding="utf-8").replace("\r\n", "\n")
    crlf = tmp_path / "crlf.json"
    crlf.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
    edited = tmp_path / "edited.json"
    edited.write_text(text.replace("Risk register", "Risk log"), encoding="utf-8")

    base = data_version(FIXTURE_PACK)
    assert data_version(FrameworkPack("FIXTURE", "x", requirements=crlf)) == base
    assert data_version(FrameworkPack("FIXTURE", "x", requirements=edited)) != base


def test_data_version_ignores_key_order(tmp_path: Path):
    parsed = json.loads(FIXTURE_REQUIREMENTS.read_text(encoding="utf-8"))
    reordered = tmp_path / "reordered.json"
    reordered.write_text(
        json.dumps(
            {rid: dict(reversed(c.items())) for rid, c in reversed(parsed.items())}
        ),
        encoding="utf-8",
    )
    assert list(json.loads(reordered.read_text(encoding="utf-8"))) != list(parsed)
    assert data_version(
        FrameworkPack("FIXTURE", "x", requirements=reordered)
    ) == data_version(FIXTURE_PACK)


def test_registry_data_versions_differ():
    assert data_version(FRAMEWORKS[EU_AI_ACT]) != data_version(
        FRAMEWORKS["NIST_AI_RMF"]
    )


def test_registry_data_versions_are_pairwise_distinct():
    versions = [data_version(pack) for pack in FRAMEWORKS.values()]
    assert len(versions) == 24
    assert len(set(versions)) == len(versions)


@pytest.mark.parametrize(
    ("requirement_id", "framework"),
    [
        ("Art. 9", EU_AI_ACT),
        ("Art. 17(1)(a)", EU_AI_ACT),
        ("NIST_AI_RMF:GOVERN 1.1", "NIST_AI_RMF"),
        ("FIXTURE:REQ-1", "FIXTURE"),
    ],
)
def test_framework_of(requirement_id: str, framework: str):
    assert framework_of(requirement_id) == framework


def _manifest(**overrides: object) -> SystemManifest:
    return SystemManifest(
        system_id="sys", intended_purpose="credit scoring", **overrides
    )


def test_resolve_targets_cli_flags_replace_the_manifest():
    manifest = _manifest(compliance_targets=["NIST_AI_RMF"])
    assert resolve_targets(manifest, [EU_AI_ACT]) == [EU_AI_ACT]


def test_resolve_targets_prefers_compliance_targets_over_compliance_target():
    manifest = _manifest(
        compliance_target="NIST_AI_RMF", compliance_targets=[EU_AI_ACT, "NIST_AI_RMF"]
    )
    assert resolve_targets(manifest, None) == [EU_AI_ACT, "NIST_AI_RMF"]
    assert resolve_targets(manifest, []) == [EU_AI_ACT, "NIST_AI_RMF"]


@pytest.mark.parametrize("target", [EU_AI_ACT, "NIST_AI_RMF"])
def test_resolve_targets_falls_back_to_compliance_target(target: str):
    assert resolve_targets(_manifest(compliance_target=target)) == [target]


def test_resolve_targets_drops_duplicates_in_order():
    manifest = _manifest(compliance_targets=["NIST_AI_RMF", EU_AI_ACT, "NIST_AI_RMF"])
    assert resolve_targets(manifest) == ["NIST_AI_RMF", EU_AI_ACT]


def test_resolve_targets_rejects_unknown_frameworks():
    with pytest.raises(ValueError, match="ISO_42001"):
        resolve_targets(_manifest(compliance_targets=["ISO_42001"]))
    with pytest.raises(ValueError, match="FIXTURE"):
        resolve_targets(_manifest(), ["FIXTURE"])


def test_resolve_targets_accepts_a_registered_fixture_pack(monkeypatch):
    monkeypatch.setitem(FRAMEWORKS, "FIXTURE", FIXTURE_PACK)
    assert resolve_targets(_manifest(), [EU_AI_ACT, "FIXTURE"]) == [
        EU_AI_ACT,
        "FIXTURE",
    ]


# --- attestable_ids / attestation_only_ids -----------------------------------


def test_attestable_ids_are_the_keys_framework_inputs_accepts():
    from opencomplai_core.frameworks import attestable_ids

    assert attestable_ids(EU_AI_ACT) == {"Art. 4", "Art. 20"}
    assert "NIST_AI_RMF:GOVERN 2.2" in attestable_ids("NIST_AI_RMF")
    assert "NIST_AI_RMF:MAP 3.4" in attestable_ids("NIST_AI_RMF")
    assert "NIST_AI_RMF:GOVERN 1.1" not in attestable_ids("NIST_AI_RMF")
    assert "ISO_IEC_27001:A.6.3" in attestable_ids("ISO_IEC_27001")
    assert attestable_ids("NOT_A_FRAMEWORK") == frozenset()


def test_attestation_only_ids_are_a_subset_of_the_attestable_ones():
    from opencomplai_core.frameworks import attestable_ids, attestation_only_ids

    # ISO/IEC 27090:5.7 also has an evaluator, so an attestation does not decide it alone.
    both = attestable_ids("ISO_IEC_27090")
    only = attestation_only_ids("ISO_IEC_27090")
    assert "ISO_IEC_27090:5.7" in both - only
    assert only < both
    assert attestation_only_ids("NIST_AI_RMF") == frozenset()
    assert attestation_only_ids("NOT_A_FRAMEWORK") == frozenset()
