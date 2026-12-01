"""The CLI says why an attested row reads Unverified when no corroborating check ran."""

from __future__ import annotations

import io
from datetime import date
from pathlib import Path

from opencomplai_cli import main
from opencomplai_cli.commands.gaps import (
    _note_attested_unchecked,
    attested_unchecked_count,
)
from opencomplai_core.gap_report import build_gap_report
from opencomplai_core.models import Attestation, FrameworkReport
from rich.console import Console

FW = "ISO_IEC_27090"
RID = f"{FW}:1"


def _reports(repo: Path | None) -> dict[str, FrameworkReport]:
    report = build_gap_report(
        "sys",
        "HEAD",
        repo_root=repo,
        requirements={
            RID: {
                "title": "t",
                "sources": [
                    {"kind": "attestation", "ref": RID},
                    {
                        "kind": "artifact",
                        "ref": "risk_register",
                        "role": "corroborating",
                    },
                ],
            }
        },
        attestations={
            RID: Attestation(
                statement="Reviewed.",
                attested_by="ciso@example.com",
                attested_at="2026-11-02",
            )
        },
        today=date(2026, 11, 11),
    )
    return {
        FW: FrameworkReport(
            framework=FW, label="x", data_version="v", disclaimer_ref="D", report=report
        )
    }


def test_counts_only_attested_rows_no_check_backed(tmp_path):
    assert attested_unchecked_count(_reports(None)) == 1
    # A repository root: the check ran (and found nothing), so the row reads Partial.
    assert attested_unchecked_count(_reports(tmp_path)) == 0


def test_hint_names_the_cause_and_the_fix(monkeypatch, tmp_path):
    err = io.StringIO()
    monkeypatch.setattr(main, "err_console", Console(file=err, width=200))
    _note_attested_unchecked(_reports(tmp_path))
    assert err.getvalue() == ""
    _note_attested_unchecked(_reports(None))
    out = " ".join(err.getvalue().split())
    assert "1 attested row(s) read Unverified because no corroborating check ran" in out
    assert "from the repository root" in out
