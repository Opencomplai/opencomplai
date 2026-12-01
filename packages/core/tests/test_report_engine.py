"""Tests for the combined scan+eval+manifest+gap-report renderer (opencomplai report)."""

import csv
import html
import io
import json
import re
import zlib
from pathlib import Path

import pytest
from opencomplai_core.engine import assess
from opencomplai_core.frameworks import FRAMEWORKS, FrameworkPack
from opencomplai_core.gap_report import build_gap_report
from opencomplai_core.models import (
    DISCLAIMER_V1,
    DISCLAIMER_V2,
    ArticleGapSource,
    ArticleGapStatus,
    AssessmentInput,
    Attestation,
    AttestationEvidence,
    FrameworkInputs,
    FrameworkReport,
    GapReport,
    GapStatus,
    ModelMetadata,
    ScanResult,
    ScanStatusArtifact,
    SystemManifest,
)
from opencomplai_core.report_engine import render_report

FIXTURE_PACK = FrameworkPack(
    "FIXTURE",
    "Fixture framework",
    requirements=Path(__file__).parent
    / "fixtures"
    / "framework_pack"
    / "requirements.json",
)


def _make_manifest() -> SystemManifest:
    return SystemManifest(
        system_id="test-sys",
        intended_purpose="rule-based scoring",
        compliance_target="EU_AI_ACT",
        high_risk_presumption=False,
        commit_ref="HEAD",
    )


def _make_risk_result():
    return assess(
        AssessmentInput(
            model=ModelMetadata(
                name="test-sys",
                version="HEAD",
                modality="text",
                use_case="rule-based scoring",
                deployment_context="local",
            )
        )
    )


def test_html_report_contains_system_id_and_rule_table():
    manifest = _make_manifest()
    risk_result = _make_risk_result()
    html_doc = render_report(manifest, risk_result=risk_result, fmt="html")
    assert isinstance(html_doc, str)
    assert "test-sys" in html_doc
    assert "<table>" in html_doc
    assert "EU AI Act, Article 6" in html_doc


def test_html_report_contains_gap_report_table_when_supplied():
    manifest = _make_manifest()
    risk_result = _make_risk_result()
    gap_report = build_gap_report("test-sys", "HEAD", risk_result=risk_result)
    html_doc = render_report(
        manifest, risk_result=risk_result, gap_report=gap_report, fmt="html"
    )
    assert "MISSING" in html_doc or "MET" in html_doc


def test_html_report_handles_missing_optional_inputs_gracefully():
    manifest = _make_manifest()
    html_doc = render_report(manifest, fmt="html")
    assert "test-sys" in html_doc
    assert "No rule-engine result supplied" in html_doc
    assert "No gap report supplied" in html_doc


def test_pdf_report_produces_valid_pdf_bytes():
    manifest = _make_manifest()
    risk_result = _make_risk_result()
    gap_report = build_gap_report("test-sys", "HEAD", risk_result=risk_result)
    pdf_bytes = render_report(
        manifest, risk_result=risk_result, gap_report=gap_report, fmt="pdf"
    )
    assert isinstance(pdf_bytes, bytes)
    assert pdf_bytes[:4] == b"%PDF"


def test_unsupported_format_raises():
    manifest = _make_manifest()
    with pytest.raises(ValueError, match="docx"):
        render_report(manifest, fmt="docx")


def test_report_does_not_import_networking_modules():
    """Air-gap compatibility: report_engine.py must not call out to services."""
    import opencomplai_core.report_engine as mod

    source = open(mod.__file__, encoding="utf-8").read()
    assert "_call_service" not in source
    assert "urllib" not in source
    assert "requests" not in source


def _framework_reports(gap_report: GapReport) -> dict[str, FrameworkReport]:
    fixture = GapReport(
        system_id="test-sys",
        commit_ref="HEAD",
        generated_at=gap_report.generated_at,
        articles=[
            ArticleGapStatus(
                article="FIXTURE:REQ-1",
                status=GapStatus.PARTIAL,
                source=ArticleGapSource.ARTIFACT,
                evidence_ref="docs/risk_register.md",
                rationale="<b>thin</b> risk register",
            )
        ],
    )
    return {
        "EU_AI_ACT": FrameworkReport(
            framework="EU_AI_ACT",
            label="EU AI Act (Regulation (EU) 2024/1689)",
            data_version="aaaaaaaaaaaa",
            disclaimer_ref="DISCLAIMER_V1",
            report=gap_report,
        ),
        "FIXTURE": FrameworkReport(
            framework="FIXTURE",
            label="Fixture framework",
            data_version="bbbbbbbbbbbb",
            disclaimer_ref="DISCLAIMER_V2",
            excluded={"FIXTURE:REQ-3": "No deployers: internal tool only."},
            report=fixture,
        ),
    }


def _envelope(html_doc: str) -> dict:
    match = re.search(
        r'<script id="oc-envelope" type="application/json">(.*?)</script>', html_doc
    )
    assert match is not None
    return json.loads(html.unescape(match[1]))


def test_framework_reports_add_one_section_per_non_eu_framework(monkeypatch):
    monkeypatch.setitem(FRAMEWORKS, "FIXTURE", FIXTURE_PACK)
    manifest = _make_manifest()
    gap_report = build_gap_report("test-sys", "HEAD", risk_result=_make_risk_result())
    html_doc = render_report(
        manifest,
        gap_report=gap_report,
        framework_reports=_framework_reports(gap_report),
        fmt="html",
    )

    section = html_doc[
        html_doc.index('<table id="gap-table">') : html_doc.index(
            "<h2>Regulatory timeline</h2>"
        )
    ]
    assert section.count("<h2>") == 1
    assert "<h2>Fixture framework</h2>" in section
    assert "Data version bbbbbbbbbbbb" in section
    assert "<td>FIXTURE:REQ-1</td><td>Risk register maintained</td>" in section
    assert "&lt;b&gt;thin&lt;/b&gt; risk register" in section
    assert "<li>FIXTURE:REQ-3: No deployers: internal tool only.</li>" in section
    assert DISCLAIMER_V2 in section

    envelope = _envelope(html_doc)
    assert envelope["disclaimer"] == DISCLAIMER_V2
    reports = envelope["payload"]["framework_reports"]
    assert list(reports) == ["EU_AI_ACT", "FIXTURE"]
    assert reports["FIXTURE"]["excluded"] == {
        "FIXTURE:REQ-3": "No deployers: internal tool only."
    }


def test_framework_reports_default_to_the_artifacts(monkeypatch):
    monkeypatch.setitem(FRAMEWORKS, "FIXTURE", FIXTURE_PACK)
    gap_report = build_gap_report("test-sys", "HEAD", risk_result=_make_risk_result())
    artifact = ScanStatusArtifact(
        install_id="install-1",
        system_id="test-sys",
        commit_ref="HEAD",
        result=ScanResult.PASS,
        rationale_hash="sha256:" + "c" * 64,
        duration_ms=1,
        gap_report=gap_report,
        framework_reports=_framework_reports(gap_report),
    )
    html_doc = render_report(_make_manifest(), artifact=artifact, fmt="html")

    assert "<h2>Fixture framework</h2>" in html_doc
    envelope = _envelope(html_doc)
    assert envelope["disclaimer"] == DISCLAIMER_V2
    assert list(envelope["payload"]["framework_reports"]) == ["EU_AI_ACT", "FIXTURE"]


def test_no_framework_reports_leaves_the_report_as_before():
    manifest = _make_manifest()
    gap_report = build_gap_report("test-sys", "HEAD", risk_result=_make_risk_result())
    for framework_reports in (None, {}):
        html_doc = render_report(
            manifest,
            gap_report=gap_report,
            framework_reports=framework_reports,
            fmt="html",
        )
        assert "{{framework_reports_section}}" not in html_doc
        # the timeline section (not a framework section) follows the gap table
        assert "</table>\n\n<h2>Regulatory timeline</h2>" in html_doc
        assert "Data version" not in html_doc
        envelope = _envelope(html_doc)
        assert envelope["disclaimer"] == DISCLAIMER_V1
        assert "framework_reports" not in envelope["payload"]


def test_pdf_report_lists_framework_rows():
    manifest = _make_manifest()
    gap_report = build_gap_report("test-sys", "HEAD", risk_result=_make_risk_result())
    pdf_bytes = render_report(
        manifest,
        gap_report=gap_report,
        framework_reports=_framework_reports(gap_report),
        fmt="pdf",
    )
    text = b"".join(
        zlib.decompress(stream)
        for stream in re.findall(rb"stream\r?\n(.*?)\r?\nendstream", pdf_bytes, re.S)
    ).decode("latin-1")
    assert "Fixture framework:" in text
    assert "FIXTURE:REQ-1: PARTIAL" in text


def _nist_reports(gap_report: GapReport) -> dict[str, FrameworkReport]:
    nist = GapReport(
        system_id="test-sys",
        commit_ref="HEAD",
        generated_at=gap_report.generated_at,
        articles=[
            ArticleGapStatus(
                article="NIST_AI_RMF:GOVERN 1.1",
                status=GapStatus.MISSING,
                source=ArticleGapSource.ARTIFACT,
                evidence_ref="docs/x.md",
                rationale="r",
            )
        ],
    )
    return {
        "NIST_AI_RMF": FrameworkReport(
            framework="NIST_AI_RMF",
            label="NIST AI RMF",
            data_version="cccccccccccc",
            disclaimer_ref="DISCLAIMER_V2",
            report=nist,
        )
    }


def test_nist_framework_section_shows_title():
    from opencomplai_core.nist_ai_rmf_subcategories import get_subcategories

    gap_report = build_gap_report("test-sys", "HEAD", risk_result=_make_risk_result())
    html_doc = render_report(
        _make_manifest(),
        gap_report=gap_report,
        framework_reports=_nist_reports(gap_report),
        fmt="html",
    )
    section = html_doc[html_doc.index("<h2>NIST AI RMF</h2>") :]
    assert html.escape(get_subcategories()["GOVERN 1.1"].outcome) in section
    assert "<td>—</td>" not in section


def test_filter_script_targets_every_gap_table(monkeypatch):
    monkeypatch.setitem(FRAMEWORKS, "FIXTURE", FIXTURE_PACK)
    gap_report = build_gap_report("test-sys", "HEAD", risk_result=_make_risk_result())
    html_doc = render_report(
        _make_manifest(),
        gap_report=gap_report,
        framework_reports=_framework_reports(gap_report),
        fmt="html",
    )
    assert "querySelectorAll('#gap-table, table.gap-table')" in html_doc
    assert "querySelector('#gap-table')" not in html_doc
    assert "cells[1]" not in html_doc
    assert html_doc.count('<table class="gap-table">') == 1


def _auditor_manifest() -> SystemManifest:
    return _make_manifest().model_copy(
        update={
            "framework_inputs": {
                "EU_AI_ACT": FrameworkInputs(
                    excluded={"Art. 24": "<script>alert(1)</script> not a distributor"},
                    attested={
                        "Art. 20": Attestation(
                            statement="Corrective actions <b>logged</b>",
                            attested_by="Ada Lovelace",
                            attested_at="2026-11-01",
                            valid_until="2027-11-01",
                            evidence=[
                                AttestationEvidence(kind="file", ref="docs/ca.md")
                            ],
                        )
                    },
                )
            }
        }
    )


def test_html_report_has_auditor_provenance_waivers_and_caveat():
    gap_report = build_gap_report("test-sys", "HEAD", risk_result=_make_risk_result())
    doc = render_report(
        _auditor_manifest(),
        gap_report=gap_report,
        manifest_sha256="ab" * 32,
        fmt="html",
    )
    assert isinstance(doc, str)
    assert "Not an audit, certification or legal assessment" in doc
    assert "@media print" in doc
    prov = doc.split("<h2>Provenance</h2>")[1].split("<h2>")[0]
    assert "Manifest SHA-256 (this file)</td><td>" + "ab" * 32 in prov
    assert gap_report.generated_at in prov
    assert "EU_AI_ACT " in prov  # framework data version
    assert "not recorded" in prov  # no artifact: no scan-time stamps
    waivers = doc.split("<h2>Waivers and attestations</h2>")[1].split("<h2>")[0]
    assert "Ada Lovelace" in waivers
    assert "2026-11-01" in waivers
    assert "2027-11-01" in waivers
    assert "file: docs/ca.md" in waivers
    # every value is escaped
    assert "<script>alert" not in doc
    assert "&lt;script&gt;alert(1)&lt;/script&gt; not a distributor" in waivers
    assert "Corrective actions &lt;b&gt;logged&lt;/b&gt;" in waivers


def test_html_report_without_waivers_says_none():
    doc = render_report(_make_manifest(), fmt="html")
    assert "None recorded in the manifest." in doc


def test_provenance_uses_the_artifacts_scan_stamps():
    artifact = ScanStatusArtifact(
        install_id="install-1",
        system_id="test-sys",
        commit_ref="HEAD",
        result=ScanResult.PASS,
        rationale_hash="sha256:" + "c" * 64,
        duration_ms=1,
        cli_version="9.9.9",
        rule_set_version="rs-1",
        timestamp="2026-11-30T10:00:00Z",
        manifest_sha256="cd" * 32,
    )
    doc = render_report(_make_manifest(), artifact=artifact, fmt="html")
    prov = doc.split("<h2>Provenance</h2>")[1].split("<h2>")[0]
    for expected in ("9.9.9", "rs-1", "2026-11-30T10:00:00Z", "cd" * 32, "not signed"):
        assert expected in prov


def _csv_rows(text: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(text)))


def test_csv_report_has_one_row_per_requirement(monkeypatch):
    monkeypatch.setitem(FRAMEWORKS, "FIXTURE", FIXTURE_PACK)
    gap_report = build_gap_report("test-sys", "HEAD", risk_result=_make_risk_result())
    frs = _framework_reports(gap_report)
    frs["FIXTURE"].excluded["FIXTURE:REQ-3"] = "=cmd|' /C calc'!A0"
    text = render_report(
        _make_manifest(), gap_report=gap_report, framework_reports=frs, fmt="csv"
    )
    assert isinstance(text, str)
    assert text.endswith("\r\n")
    rows = _csv_rows(text)
    assert rows[0] == [
        "framework",
        "requirement",
        "title",
        "status",
        "evidence_class",
        "source",
        "evidence_ref",
        "rationale",
        "sources",
        "data_version",
    ]
    body = rows[1:]
    assert all(len(r) == len(rows[0]) for r in body)
    eu = [r for r in body if r[0] == "EU_AI_ACT"]
    assert [r[1] for r in eu] == [a.article for a in gap_report.articles]
    by_req = {r[1]: r for r in body}
    fixture = by_req["FIXTURE:REQ-1"]
    assert fixture[3] == "partial"
    assert fixture[6] == "docs/risk_register.md"
    assert fixture[7] == "<b>thin</b> risk register"  # CSV is not HTML: unescaped
    assert fixture[9] == "bbbbbbbbbbbb"
    # an excluded requirement is a row, and a formula cannot start a cell
    waived = by_req["FIXTURE:REQ-3"]
    assert waived[3] == "excluded"
    assert waived[7].startswith("'=")
    # deterministic: same inputs, same bytes
    assert text == render_report(
        _make_manifest(), gap_report=gap_report, framework_reports=frs, fmt="csv"
    )


def test_csv_report_without_a_gap_report_is_just_the_header():
    text = render_report(_make_manifest(), fmt="csv")
    assert len(_csv_rows(text)) == 1


def test_report_html_has_regulatory_timeline_section():
    manifest = _make_manifest()
    risk_result = _make_risk_result()
    gap_report = build_gap_report("test-sys", "HEAD", risk_result=risk_result)
    html_doc = render_report(manifest, gap_report=gap_report, fmt="html")
    assert isinstance(html_doc, str)
    assert "<h2>Regulatory timeline</h2>" in html_doc
    assert "2027-12-02" in html_doc
    assert "2028-08-02" in html_doc
    assert "date unconfirmed" in html_doc
    assert "pending founder review" in html_doc
    assert not re.search(
        r"\b(days|ago|upcoming|in force)\b",
        html_doc.split("<h2>Regulatory timeline</h2>")[1].split(
            "<h2>Eval summary</h2>"
        )[0],
    )

    # the signed/ingested envelope does not carry the timeline
    envelope = re.search(
        r'<script id="oc-envelope" type="application/json">(.*?)</script>',
        html_doc,
        re.S,
    )
    assert envelope
    assert "regulatory_timeline" not in envelope.group(1)
    assert "2027-12-02" not in envelope.group(1)

    # no gap report: no heading at all
    assert "Regulatory timeline" not in render_report(manifest, fmt="html")
