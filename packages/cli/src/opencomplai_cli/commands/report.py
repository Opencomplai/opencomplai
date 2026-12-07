"""`opencomplai report` command."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import typer
from opencomplai_core.backlog import SortOrder
from opencomplai_core.engine import assess
from opencomplai_core.models import (
    AssessmentInput,
    FrameworkReport,
    ModelMetadata,
    ScanStatusArtifact,
    SystemManifest,
)
from opencomplai_core.report_engine import render_report


def report_cmd(
    manifest_file: Path = typer.Option(
        Path("system-manifest.json"),
        "--manifest",
        "-m",
        help="Path to system manifest JSON file",
    ),
    artifact_file: Path | None = typer.Option(
        Path("compliance-artifact.json"),
        "--artifact",
        help="Path to a compliance-artifact.json (ScanStatusArtifact) — optional",
    ),
    gap_report_file: Path | None = typer.Option(
        None,
        "--gap-report",
        help="Path to a GapReport JSON file, e.g. from `opencomplai gaps --output json` "
        "(overrides any gap_report embedded in --artifact)",
    ),
    output_file: Path = typer.Option(
        Path("report.html"), "--output", "-o", help="Output path (.html, .pdf or .csv)"
    ),
    sort: SortOrder = typer.Option(
        SortOrder.article,
        "--sort",
        help="Row order: article (default) or priority (deadline, severity, effort)",
    ),
) -> None:
    """
    Render a single shareable report combining manifest + rule results + gap report +
    eval/scan summaries.

    Air-gap compatible: reads only local files, makes no network calls, and does not
    replace the Annex IV dossier (`opencomplai docs generate`) or the CI gate
    (`opencomplai check`).
    """
    from opencomplai_cli import main as _m

    if not manifest_file.exists():
        _m.err_console.print(
            f"[red]Error:[/red] manifest file not found: {manifest_file}"
        )
        _m.err_console.print("Run [bold]opencomplai init[/bold] first.")
        sys.exit(2)
    try:
        manifest_bytes = manifest_file.read_bytes()
        manifest = SystemManifest.model_validate(
            json.loads(manifest_bytes.decode("utf-8-sig"))
        )
    except Exception as e:
        _m.err_console.print(f"[red]Validation error:[/red] {e}")
        sys.exit(2)

    artifact = None
    if artifact_file is not None and artifact_file.exists():
        artifact = ScanStatusArtifact.model_validate(
            json.loads(artifact_file.read_text(encoding="utf-8"))
        )

    gap_report = None
    framework_reports: dict[str, FrameworkReport] = {}
    if gap_report_file is not None:
        if not gap_report_file.exists():
            _m.err_console.print(
                f"[red]Error:[/red] gap report not found: {gap_report_file}"
            )
            sys.exit(2)
        gap_report, framework_reports = _m._read_gap_report(gap_report_file)

    assessment_input = AssessmentInput(
        model=ModelMetadata(
            name=manifest.system_id,
            version=manifest.commit_ref,
            modality="text",
            use_case=manifest.intended_purpose,
            deployment_context="local",
        )
    )
    risk_result = assess(assessment_input)

    fmt = {".pdf": "pdf", ".csv": "csv"}.get(output_file.suffix.lower(), "html")
    rendered = render_report(
        manifest,
        artifact=artifact,
        gap_report=gap_report,
        risk_result=risk_result,
        framework_reports=framework_reports,
        fmt=fmt,
        sort=sort,
        # CRLF hashed as LF, as `check` does, so one manifest has one digest
        manifest_sha256=hashlib.sha256(
            manifest_bytes.replace(b"\r\n", b"\n")
        ).hexdigest(),
    )

    if isinstance(rendered, bytes):
        output_file.write_bytes(rendered)
    elif fmt == "csv":
        # BOM so Excel reads UTF-8; newline="" keeps the CRLF row ends as rendered
        output_file.write_text(rendered, encoding="utf-8-sig", newline="")
    else:
        output_file.write_text(rendered, encoding="utf-8")

    _m.console.print(f"[bold green]Wrote report to {output_file}[/bold green]")
