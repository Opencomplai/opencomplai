"""Haytham Option A (3 Dec 2026, beta, pending legal review): a UK_FCA_AI_CONTROLS row that
reaches Met by attestation reads "Met (attested)" in the CLI table and the HTML/PDF report.
Display only: the status stays `met` in JSON/CSV, and other frameworks print MET as before."""

from __future__ import annotations

import io
from collections.abc import Callable
from datetime import date

import pytest
from opencomplai_cli import main
from opencomplai_cli.commands.gaps import _print_framework_gaps
from opencomplai_core.gap_report import build_gap_report
from opencomplai_core.models import Attestation, FrameworkReport, GapStatus
from opencomplai_core.report_engine import render_framework_section
from opencomplai_core.status_display import is_met_attested, status_label
from rich.console import Console


def _report(
    fw: str, sources: Callable[[str], list[dict]], attested: bool = True
) -> FrameworkReport:
    rid = f"{fw}:X-01"
    report = build_gap_report(
        "sys",
        "HEAD",
        requirements={rid: {"title": "t", "sources": sources(rid)}},
        attestations=(
            {
                rid: Attestation(
                    statement="Control in place.",
                    attested_by="Head of Payments Operations",
                    attested_at="2026-11-02",
                )
            }
            if attested
            else {}
        ),
        today=date(2026, 11, 11),
    )
    return FrameworkReport(
        framework=fw, label=fw, data_version="v", disclaimer_ref="D", report=report
    )


def _attestation_only(rid):
    return [{"kind": "attestation", "ref": rid}]


def _table(fr: FrameworkReport, monkeypatch) -> str:
    out = io.StringIO()
    monkeypatch.setattr(main, "console", Console(file=out, width=250))
    _print_framework_gaps(fr)
    return out.getvalue()


def test_uk_fca_attested_met_row_reads_met_attested(monkeypatch):
    fr = _report("UK_FCA_AI_CONTROLS", _attestation_only)
    row = fr.report.articles[0]
    assert row.status is GapStatus.MET  # the enum does not change
    assert is_met_attested(fr.framework, row)
    assert status_label(fr.framework, row) == "Met (attested)"
    assert "Met (attested)" in _table(fr, monkeypatch)
    assert ">Met (attested)<" in render_framework_section(fr)
    assert fr.model_dump(mode="json")["report"]["articles"][0]["status"] == "met"


@pytest.mark.parametrize("fw", ["ISO_IEC_27090", "NIST_AI_RMF", "UK_AGENTIC"])
def test_other_frameworks_keep_met(monkeypatch, fw):
    fr = _report(fw, _attestation_only)
    row = fr.report.articles[0]
    assert row.status is GapStatus.MET
    assert status_label(fw, row) == "MET"
    table = _table(fr, monkeypatch)
    assert "MET" in table
    assert "attested)" not in table
    assert ">MET<" in render_framework_section(fr)


def test_uk_fca_unattested_row_is_unchanged(monkeypatch):
    fr = _report("UK_FCA_AI_CONTROLS", _attestation_only, attested=False)
    row = fr.report.articles[0]
    assert row.status is GapStatus.UNVERIFIED
    assert status_label(fr.framework, row) == "UNVERIFIED"
    assert "attested)" not in _table(fr, monkeypatch)
