"""SBOM and vulnerability-scan reports read as evidence: formats, freshness, rules,
the probes built on them, and the `required` corroborating source."""

from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from opencomplai_core import report_evidence
from opencomplai_core.frameworks import FRAMEWORKS, pack_requirements
from opencomplai_core.gap_probes import (
    _probe_row,
    corroboration_status,
    probe_exists,
    registry_snapshot,
    run_artifact_probe,
)
from opencomplai_core.gap_report import build_gap_report
from opencomplai_core.models import Attestation, GapStatus
from opencomplai_core.probe_registry import parse_probe_file

FIXTURES = Path(__file__).parent / "fixtures" / "reports"
TODAY = date(2026, 11, 30)  # the fixtures are dated 2026-11-20: ten days old
LATER = date(2027, 3, 1)  # past both age limits
SBOMS = ("cyclonedx.json", "spdx.json")
SCANS = ("pip-audit.json", "osv-scanner.json", "trivy.json", "grype.json")


def _load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _repo(tmp_path: Path, files: dict[str, object]) -> Path:
    for rel, content in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            content if isinstance(content, str) else json.dumps(content),
            encoding="utf-8",
        )
        _age(path)
    return tmp_path


def _age(path: Path) -> None:
    """Date the file ten days before TODAY: undated reports fall back to the file date."""
    stamp = datetime.combine(
        TODAY - timedelta(days=10), datetime.min.time()
    ).timestamp()
    os.utime(path, (stamp, stamp))


def _assess(kind, rule, name_or_data, tmp_path, today=TODAY, days=30):
    data = _load(name_or_data) if isinstance(name_or_data, str) else name_or_data
    path = tmp_path / "report.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    _age(path)
    return report_evidence.assess(kind, rule, days, [("report.json", path)], today)


def _clear_findings(name: str):
    """The fixture scan with its findings removed (a clean scan that still scanned)."""
    data = _load(name)
    if name == "pip-audit.json":
        for dep in data["dependencies"]:
            dep["vulns"] = []
    elif name == "osv-scanner.json":
        for pkg in data["results"][0]["packages"]:
            pkg["vulnerabilities"] = []
    elif name == "trivy.json":
        data["Results"][0]["Vulnerabilities"] = None
    else:
        data["matches"] = []
    return data


def _unfixable(name: str):
    """The fixture scan, its high finding having no fix available."""
    data = _load(name)
    if name == "pip-audit.json":
        data["dependencies"][1]["vulns"][0]["fix_versions"] = []
    elif name == "osv-scanner.json":
        data["results"][0]["packages"][0]["vulnerabilities"][0]["affected"] = []
    elif name == "trivy.json":
        data["Results"][0]["Vulnerabilities"][0]["FixedVersion"] = ""
    else:
        data["matches"][0]["vulnerability"]["fix"] = {
            "versions": [],
            "state": "not-fixed",
        }
    return data


# --- SBOM ---------------------------------------------------------------------


@pytest.mark.parametrize("name", SBOMS)
def test_sbom_with_components_and_a_recent_date_is_evidence(tmp_path, name):
    got = _assess("sbom", None, name, tmp_path, days=90)
    assert got.evidenced, got.detail
    assert "lists 2 components" in got.detail or "lists 1 component" in got.detail


def test_spdx_root_package_alone_is_not_a_component_list(tmp_path):
    data = _load("spdx.json")
    data["packages"] = data["packages"][:1]
    got = _assess("sbom", None, data, tmp_path, days=90)
    assert not got.evidenced
    assert "lists 0 components" in got.detail


@pytest.mark.parametrize("name", SBOMS)
def test_sbom_older_than_the_limit_is_not_evidence(tmp_path, name):
    got = _assess("sbom", None, name, tmp_path, today=LATER, days=90)
    assert not got.evidenced
    assert "not recent" in got.detail
    assert "limit 90" in got.detail


def test_sbom_dated_in_the_future_is_not_evidence(tmp_path):
    got = _assess("sbom", None, "cyclonedx.json", tmp_path, today=date(2026, 10, 1))
    assert not got.evidenced
    assert "in the future" in got.detail


def test_empty_component_list_is_not_evidence(tmp_path):
    data = _load("cyclonedx.json")
    data["components"] = []
    assert not _assess("sbom", None, data, tmp_path).evidenced


@pytest.mark.parametrize(
    "content",
    ["{not json", "[]", '"text"', '{"parts": ["bolt"]}', '{"bomFormat": "Other"}'],
)
def test_malformed_or_foreign_sbom_is_not_evidence(tmp_path, content):
    path = tmp_path / "bad.json"
    path.write_text(content, encoding="utf-8")
    got = report_evidence.assess("sbom", None, 90, [("bad.json", path)], TODAY)
    assert not got.evidenced
    assert "none of 1 candidate file is a recognised SBOM" in got.detail


def test_scan_report_is_not_an_sbom_and_the_reverse(tmp_path):
    assert not _assess("sbom", None, "trivy.json", tmp_path).evidenced
    got = _assess("vuln_scan", report_evidence.RULE_CLEAN, "cyclonedx.json", tmp_path)
    assert not got.evidenced
    assert "recognised" in got.detail


def test_file_date_is_used_when_the_report_has_no_date(tmp_path):
    path = tmp_path / "pip-audit.json"
    path.write_text(json.dumps(_clear_findings("pip-audit.json")), encoding="utf-8")
    old = datetime(2026, 1, 1).timestamp()
    os.utime(path, (old, old))
    got = report_evidence.assess(
        "vuln_scan", report_evidence.RULE_FIXABLE, 30, [("pip-audit.json", path)], TODAY
    )
    assert not got.evidenced
    assert "by its file date" in got.detail
    new = datetime.combine(TODAY - timedelta(days=2), datetime.min.time()).timestamp()
    os.utime(path, (new, new))
    assert report_evidence.assess(
        "vuln_scan", report_evidence.RULE_FIXABLE, 30, [("pip-audit.json", path)], TODAY
    ).evidenced


# --- vulnerability scans ------------------------------------------------------


@pytest.mark.parametrize("name", SCANS)
def test_a_high_finding_with_a_fix_fails_both_rules(tmp_path, name):
    for rule in report_evidence.RULES:
        got = _assess("vuln_scan", rule, name, tmp_path)
        assert not got.evidenced, (name, rule, got.detail)
        assert "1 high, critical or unrated finding, 1 with a fix" in got.detail


@pytest.mark.parametrize("name", SCANS)
def test_a_high_finding_without_a_fix_fails_only_the_clean_rule(tmp_path, name):
    data = _unfixable(name)
    fixable = _assess("vuln_scan", report_evidence.RULE_FIXABLE, data, tmp_path)
    clean = _assess("vuln_scan", report_evidence.RULE_CLEAN, data, tmp_path)
    if name == "pip-audit.json":  # no severity: still counted, still no fix
        assert fixable.evidenced
        assert not clean.evidenced
    else:
        assert fixable.evidenced, fixable.detail
        assert not clean.evidenced
    assert "0 with a fix" in clean.detail


@pytest.mark.parametrize("name", SCANS)
def test_a_clean_scan_that_scanned_something_is_evidence(tmp_path, name):
    data = _clear_findings(name)
    for rule in report_evidence.RULES:
        got = _assess("vuln_scan", rule, data, tmp_path)
        assert got.evidenced, (name, rule, got.detail)


def test_medium_and_low_findings_do_not_count(tmp_path):
    data = _load("trivy.json")
    data["Results"][0]["Vulnerabilities"][0]["Severity"] = "MEDIUM"
    assert _assess("vuln_scan", report_evidence.RULE_CLEAN, data, tmp_path).evidenced
    data = _load("grype.json")
    data["matches"][0]["vulnerability"]["severity"] = "Low"
    assert _assess("vuln_scan", report_evidence.RULE_CLEAN, data, tmp_path).evidenced


def test_an_unrated_finding_counts_as_severe(tmp_path):
    data = _load("trivy.json")
    data["Results"][0]["Vulnerabilities"][0].pop("Severity")
    assert not _assess(
        "vuln_scan", report_evidence.RULE_FIXABLE, data, tmp_path
    ).evidenced


def test_osv_severity_falls_back_to_the_group_score(tmp_path):
    data = _load("osv-scanner.json")
    vuln = data["results"][0]["packages"][0]["vulnerabilities"][0]
    del vuln["database_specific"]
    assert not _assess(
        "vuln_scan", report_evidence.RULE_CLEAN, data, tmp_path
    ).evidenced
    data["results"][0]["packages"][0]["groups"][0]["max_severity"] = "5.0"
    assert _assess("vuln_scan", report_evidence.RULE_CLEAN, data, tmp_path).evidenced


@pytest.mark.parametrize(
    "data",
    [
        {"dependencies": []},
        {"results": []},
        {"SchemaVersion": 2, "Results": []},
        {"matches": [], "descriptor": {"name": "grype"}},
    ],
)
def test_a_scan_that_scanned_nothing_is_not_evidence(tmp_path, data):
    got = _assess("vuln_scan", report_evidence.RULE_CLEAN, data, tmp_path)
    assert not got.evidenced
    assert "nothing scanned" in got.detail


@pytest.mark.parametrize("name", ["trivy.json", "grype.json"])  # the dated ones
def test_a_stale_scan_is_not_evidence(tmp_path, name):
    got = _assess(
        "vuln_scan",
        report_evidence.RULE_FIXABLE,
        _clear_findings(name),
        tmp_path,
        today=LATER,
    )
    assert not got.evidenced
    assert "not recent" in got.detail


@pytest.mark.parametrize(
    "content", ["{not json", "[1, 2]", '{"results": [{"x": 1}]}', "{}"]
)
def test_malformed_or_foreign_scan_is_not_evidence(tmp_path, content):
    path = tmp_path / "bad.json"
    path.write_text(content, encoding="utf-8")
    got = report_evidence.assess(
        "vuln_scan", report_evidence.RULE_CLEAN, 30, [("bad.json", path)], TODAY
    )
    assert not got.evidenced
    assert "recognised vulnerability-scan report" in got.detail


def test_with_two_recent_scans_both_must_pass_and_old_ones_are_ignored(tmp_path):
    good = tmp_path / "a.json"
    bad = tmp_path / "b.json"
    old = tmp_path / "c.json"
    good.write_text(json.dumps(_clear_findings("trivy.json")), encoding="utf-8")
    bad.write_text(json.dumps(_load("grype.json")), encoding="utf-8")
    stale = _load("trivy.json")
    stale["CreatedAt"] = "2025-01-01T00:00:00Z"
    old.write_text(json.dumps(stale), encoding="utf-8")
    rule = report_evidence.RULE_FIXABLE
    files = [("a.json", good), ("c.json", old)]
    got = report_evidence.assess("vuln_scan", rule, 30, files, TODAY)
    assert got.evidenced
    assert "1 older report ignored" in got.detail
    got = report_evidence.assess(
        "vuln_scan", rule, 30, [*files, ("b.json", bad)], TODAY
    )
    assert not got.evidenced


def test_unknown_kind_or_rule_is_an_error(tmp_path):
    with pytest.raises(ValueError, match="unknown report check"):
        report_evidence.assess("other", None, 30, [], TODAY)
    with pytest.raises(ValueError, match="unknown report check"):
        report_evidence.assess("vuln_scan", "nope", 30, [], TODAY)


def test_today_comes_from_the_environment_when_not_given(monkeypatch):
    monkeypatch.setenv("OPENCOMPLAI_NOW", "2026-11-30T00:00:00Z")
    assert report_evidence.today_from_env() == date(2026, 11, 30)
    assert report_evidence.today_from_env(date(2027, 1, 1)) == date(2027, 1, 1)
    monkeypatch.setenv("OPENCOMPLAI_NOW", "garbage")  # falls back to the real date
    assert report_evidence.today_from_env() >= date(2026, 11, 30)


# --- the probes ---------------------------------------------------------------

REFS = ("sbom_report", "vuln_scan_fixed", "vuln_scan_clean")


@pytest.mark.parametrize("ref", REFS)
def test_the_probes_are_registered_as_report_probes(ref):
    assert probe_exists(ref)
    entry = registry_snapshot()[ref]
    assert entry["type"] == "report"
    assert entry["report"]["max_age_days"] in (30, 90)
    assert entry["provenance"]["needs_founder_review"] is True


def test_the_shipped_probe_file_parses():
    path = (
        Path(report_evidence.__file__).parent / "probes" / "supply_chain_reports.json"
    )
    assert set(parse_probe_file(path)) == set(REFS)


def test_sbom_probe_by_file_name_and_content(tmp_path):
    repo = _repo(tmp_path, {"build/app.cdx.json": _load("cyclonedx.json")})
    result = run_artifact_probe("sbom_report", repo, TODAY)
    assert result.found_paths == ["build/app.cdx.json"]
    assert result.content_markers_met is True
    row, evidenced = corroboration_status("sbom_report", repo, TODAY)
    assert evidenced
    assert row.status == GapStatus.PARTIAL
    assert row.confidence == 0.6
    assert "build/app.cdx.json" in row.rationale
    assert "Heuristic only" in row.rationale


def test_probe_with_no_file_is_missing_and_without_a_root_unverified(tmp_path):
    repo = _repo(tmp_path, {"README.md": "x"})
    row, evidenced = corroboration_status("vuln_scan_fixed", repo, TODAY)
    assert row.status == GapStatus.MISSING
    assert not evidenced
    assert _probe_row("vuln_scan_fixed", None).status == GapStatus.UNVERIFIED
    assert corroboration_status("vuln_scan_fixed", None) is None


def test_probe_with_a_stale_or_foreign_file_is_partial_and_not_evidence(tmp_path):
    repo = _repo(
        tmp_path,
        {"security/trivy-report.json": _clear_findings("trivy.json")},
    )
    row, evidenced = corroboration_status("vuln_scan_clean", repo, LATER)
    assert not evidenced
    assert row.status == GapStatus.PARTIAL
    assert row.confidence == 0.35
    assert "not recent" in row.rationale
    assert "Not evidence" in row.rationale
    repo2 = _repo(tmp_path / "two", {"vuln-list.json": '{"a": 1}'})
    row2, evidenced2 = corroboration_status("vuln_scan_clean", repo2, TODAY)
    assert not evidenced2
    assert "recognised" in row2.rationale


def test_probe_ignores_site_packages_and_vendored_dirs(tmp_path):
    repo = _repo(
        tmp_path,
        {
            "venv/lib/site-packages/x/sbom.json": _load("cyclonedx.json"),
            "node_modules/y/bom.json": _load("cyclonedx.json"),
        },
    )
    assert run_artifact_probe("sbom_report", repo, TODAY).found_paths == []


def test_probe_reads_the_pinned_clock_when_no_date_is_given(tmp_path, monkeypatch):
    repo = _repo(tmp_path, {"sbom.json": _load("cyclonedx.json")})
    monkeypatch.setenv("OPENCOMPLAI_NOW", "2026-11-30")
    assert run_artifact_probe("sbom_report", repo).content_markers_met is True
    monkeypatch.setenv("OPENCOMPLAI_NOW", "2027-06-01")
    assert run_artifact_probe("sbom_report", repo).content_markers_met is False


# --- probe file format faults -------------------------------------------------

_GOOD = {
    "type": "report",
    "patterns": ["**/x.json"],
    "noun": "x",
    "provenance": {"source": "s", "confidence": "low"},
    "report": {"kind": "sbom", "max_age_days": 10},
}


@pytest.mark.parametrize(
    "change",
    [
        {"report": {"kind": "other", "max_age_days": 10}},
        {"report": {"kind": "sbom", "max_age_days": 0}},
        {"report": {"kind": "sbom", "max_age_days": True}},
        {"report": {"kind": "sbom", "max_age_days": 10, "rule": "no_high_critical"}},
        {"report": {"kind": "vuln_scan", "max_age_days": 10}},
        {"report": {"kind": "vuln_scan", "rule": "x", "max_age_days": 10}},
        {"report": {"kind": "sbom", "max_age_days": 10, "extra": 1}},
        {"markers": {}},
        {"report": None},
    ],
)
def test_report_probe_format_faults_name_file_and_ref(tmp_path, change):
    body = {**_GOOD, **change}
    path = tmp_path / "f.json"
    path.write_text(
        json.dumps({"family": "x", "probes": {"ref_a": body}}), encoding="utf-8"
    )
    with pytest.raises(ValueError, match=r"f\.json.*ref_a"):
        parse_probe_file(path)


def test_report_probe_needs_noun_provenance_and_report(tmp_path):
    for key in ("noun", "provenance", "report"):
        body = {k: v for k, v in _GOOD.items() if k != key}
        path = tmp_path / "g.json"
        path.write_text(
            json.dumps({"family": "x", "probes": {"ref_a": body}}), encoding="utf-8"
        )
        with pytest.raises(ValueError, match=key):
            parse_probe_file(path)


# --- the wired rows and the required source -----------------------------------

WIRED = {
    "CRA": {
        "CRA:Annex I Part II (1)": "sbom_report",
        "CRA:Annex I Part II (2)": "vuln_scan_fixed",
        "CRA:Annex I Part I (2)(a)": "vuln_scan_clean",
    },
    "NIS2": {
        "NIS2:Art. 21(2)(d)": "sbom_report",
        "NIS2:Art. 21(2)(e)": "vuln_scan_fixed",
    },
}


@pytest.mark.parametrize(("key", "rows"), WIRED.items())
def test_the_five_rows_carry_a_required_corroborating_report_source(key, rows):
    data = pack_requirements(FRAMEWORKS[key])
    for rid, ref in rows.items():
        sources = data[rid]["sources"]
        assert {
            "kind": "artifact",
            "ref": ref,
            "role": "corroborating",
            "required": True,
        } in sources
        assert sources[0]["kind"] == "attestation"
        assert data[rid]["evidence_class"] == "hybrid"
        assert data[rid]["needs_founder_review"] is True


def _gap_row(tmp_path, rid, files, *, attest, today=TODAY):
    key = rid.split(":")[0]
    repo = _repo(tmp_path, files)
    report = build_gap_report(
        "sys",
        "HEAD",
        repo_root=repo,
        requirements={rid: pack_requirements(FRAMEWORKS[key])[rid]},
        attestations={
            rid: Attestation(
                statement="Reviewed by the product security lead.",
                attested_by="lead@example.com",
                attested_at="2026-11-02",
            )
        }
        if attest
        else {},
        today=today,
    )
    return report.articles[0]


def test_attested_row_is_met_only_while_the_report_is_recent(tmp_path):
    rid = "CRA:Annex I Part II (1)"
    # The older sbom_file probe would corroborate on its own; the report must pass too.
    row = _gap_row(
        tmp_path / "a", rid, {"sbom.json": _load("cyclonedx.json")}, attest=True
    )
    assert row.status == GapStatus.MET
    assert row.corroborated is True
    assert "(sbom_report)" in row.rationale

    stale = _gap_row(
        tmp_path / "b",
        rid,
        {"sbom.json": _load("cyclonedx.json")},
        attest=True,
        today=LATER,
    )
    assert stale.status == GapStatus.PARTIAL
    assert stale.corroborated is False
    assert "required check 'sbom_report' is not met" in stale.rationale
    assert "not recent" in stale.rationale

    header_only = {"bomFormat": "CycloneDX", "specVersion": "1.5", "components": []}
    empty = _gap_row(tmp_path / "c", rid, {"sbom.json": header_only}, attest=True)
    assert empty.status == GapStatus.PARTIAL
    assert "lists 0 components" in empty.rationale

    absent = _gap_row(tmp_path / "d", rid, {"README.md": "x"}, attest=True)
    assert absent.status == GapStatus.PARTIAL


def test_unattested_row_is_never_met_from_a_report_alone(tmp_path):
    rid = "NIS2:Art. 21(2)(d)"
    row = _gap_row(
        tmp_path / "a", rid, {"sbom.json": _load("cyclonedx.json")}, attest=False
    )
    assert row.status != GapStatus.MET
    nothing = _gap_row(tmp_path / "b", rid, {"README.md": "x"}, attest=False)
    assert nothing.status == GapStatus.MISSING


def test_vulnerability_rows_follow_the_scan(tmp_path):
    rid = "CRA:Annex I Part II (2)"
    clean = _gap_row(
        tmp_path / "a",
        rid,
        {"scan/trivy.json": _clear_findings("trivy.json")},
        attest=True,
    )
    assert clean.status == GapStatus.MET
    assert "(vuln_scan_fixed)" in clean.rationale
    dirty = _gap_row(
        tmp_path / "b", rid, {"scan/trivy.json": _load("trivy.json")}, attest=True
    )
    assert dirty.status == GapStatus.PARTIAL
    assert "1 high, critical or unrated finding, 1 with a fix" in dirty.rationale
    nofix = _gap_row(
        tmp_path / "c",
        "NIS2:Art. 21(2)(e)",
        {"scan/trivy.json": _unfixable("trivy.json")},
        attest=True,
    )
    assert nofix.status == GapStatus.MET
    strict = _gap_row(
        tmp_path / "d",
        "CRA:Annex I Part I (2)(a)",
        {"scan/trivy.json": _unfixable("trivy.json")},
        attest=True,
    )
    assert strict.status == GapStatus.PARTIAL
