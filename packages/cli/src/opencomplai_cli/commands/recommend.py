"""`opencomplai recommend` command."""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import typer
from opencomplai_core.backlog import SortOrder
from opencomplai_core.engine import assess
from opencomplai_core.eval_engine import run_evals
from opencomplai_core.frameworks import EU_AI_ACT
from opencomplai_core.gap_probes import qms_clause_results, summarise_qms_clauses
from opencomplai_core.models import AssessmentInput, ModelMetadata, SystemManifest
from opencomplai_core.recommend_engine import render_recommendations

from opencomplai_cli.commands.gaps import (
    _ATTESTATIONS_FILE_HELP,
    _ATTESTATIONS_REMOTE_HELP,
)

_WITHOUT_GAP_REPORT = " Only used when --gap-report is not supplied."


def recommend_cmd(
    manifest_file: Path = typer.Option(
        Path("system-manifest.json"),
        "--manifest",
        "-m",
        help="Path to system manifest JSON file (used when --gap-report is not supplied)",
    ),
    commit_ref: str = typer.Option("HEAD", "--commit-ref", help="Git commit reference"),
    gap_report_file: Path | None = typer.Option(
        None,
        "--gap-report",
        help="Path to a GapReport JSON file from a prior `opencomplai gaps --output json`",
    ),
    scan_report_file: Path | None = typer.Option(
        None,
        "--scan-report",
        help="Path to a CorroborationReport JSON file (only used when --gap-report is not supplied)",
    ),
    sample_set_file: Path | None = typer.Option(
        None,
        "--sample-set",
        help="Path to EvalSampleSet JSON (only used when --gap-report is not supplied)",
    ),
    output_dir: Path = typer.Option(
        Path("./fixes"),
        "--output",
        "-o",
        help="Directory to write remediation templates to",
    ),
    repo_root: Path = typer.Option(
        Path("."),
        "--repo-root",
        help="Repository root for artifact path probes (Arts. 9/13/14/16/17/24/43), "
        "including the Art. 17 QMS per-clause breakdown",
    ),
    sort: SortOrder = typer.Option(
        SortOrder.article,
        "--sort",
        help="Row order: article (default) or priority (deadline, severity, effort)",
    ),
    attestations_file: Path | None = typer.Option(
        None,
        "--attestations-file",
        help=_ATTESTATIONS_FILE_HELP + _WITHOUT_GAP_REPORT,
    ),
    attestations_remote: bool = typer.Option(
        False,
        "--attestations-remote",
        help=_ATTESTATIONS_REMOTE_HELP + _WITHOUT_GAP_REPORT,
    ),
) -> None:
    """
    Write copy-paste remediation templates for every Missing/Partial gap-report row.

    Templates are static content generation, mapped 1:1 to `opencomplai gaps` article
    rows — no code execution, no interaction with signing/evidence, and no network
    calls unless you opt in to fetching an attestation bundle (--attestations-remote
    or `attestations: {source: remote}` in opencomplai.yaml).
    """
    from opencomplai_cli import main as _m

    if gap_report_file is not None:
        if not gap_report_file.exists():
            _m.err_console.print(
                f"[red]Error:[/red] gap report not found: {gap_report_file}"
            )
            sys.exit(2)
        _m._warn_attestations_unused(
            attestations_file, attestations_remote, "a gap report was supplied"
        )
        report, framework_reports = _m._read_gap_report(gap_report_file)
    else:
        if not manifest_file.exists():
            _m.err_console.print(
                f"[red]Error:[/red] manifest file not found: {manifest_file}"
            )
            _m.err_console.print(
                "Run [bold]opencomplai init[/bold] first, or pass --gap-report."
            )
            sys.exit(2)
        try:
            manifest = SystemManifest.model_validate(
                json.loads(manifest_file.read_text(encoding="utf-8-sig"))
            )
        except Exception as e:
            _m.err_console.print(f"[red]Validation error:[/red] {e}")
            sys.exit(2)

        targets = _m._resolve_targets_or_exit(manifest, None)
        today = datetime.now(UTC).date()
        manifest, _ = _m._with_attestations(
            manifest,
            targets,
            file_flag=attestations_file,
            remote_flag=attestations_remote,
            repo_root=repo_root,
            today=today,
        )
        assessment_input = AssessmentInput(
            model=ModelMetadata(
                name=manifest.system_id,
                version=commit_ref,
                modality="text",
                use_case=manifest.intended_purpose,
                deployment_context="local",
            )
        )
        risk_result = assess(assessment_input)

        corroboration_report = None
        if scan_report_file is not None:
            if not scan_report_file.exists():
                _m.err_console.print(
                    f"[red]Error:[/red] scan report not found: {scan_report_file}"
                )
                sys.exit(2)
            corroboration_report = _m._read_scan_report(scan_report_file)

        eval_report = None
        sample_set = _m._load_sample_set(sample_set_file, manifest)
        if sample_set is not None:
            sample_set = sample_set.model_copy(update={"commit_ref": commit_ref})
            eval_report = run_evals(manifest.system_id, commit_ref, sample_set)

        framework_reports = _m._evaluate_targets_or_exit(
            manifest,
            targets,
            today=today,
            commit_ref=commit_ref,
            risk_result=risk_result,
            corroboration_report=corroboration_report,
            eval_report=eval_report,
            repo_root=repo_root.resolve(),
        )
        report = framework_reports[EU_AI_ACT].report

    # The EU AI Act report as before, then every natively evaluated framework;
    # derived ones (NIST AI RMF) re-project EU rows that already have fixes.
    reports = [report] + [
        framework_report.report
        for fw, framework_report in framework_reports.items()
        if fw != EU_AI_ACT and framework_report.derived_from is None
    ]
    resolved_repo_root = repo_root.resolve()
    written = [
        path
        for gap_report in reports
        for path in render_recommendations(
            gap_report, output_dir, repo_root=resolved_repo_root, sort=sort
        )
    ]

    if not written:
        _m.console.print(
            "[green]No Missing/Partial gap-report rows — nothing to recommend.[/green]"
        )
        return

    _m.console.print(
        f"[bold]Wrote {len(written)} remediation template(s) to {output_dir}[/bold]"
    )
    for path in written:
        _m.console.print(f"  {path}")

    if any(row.article == "Art. 17" for row in report.articles):
        counts = summarise_qms_clauses(qms_clause_results(resolved_repo_root))
        unfilled = f", {counts.unfilled}/13 unfilled" if counts.unfilled else ""
        _m.console.print(
            f"\n[bold]Art. 17 QMS per-clause:[/bold] {counts.present}/13 present"
            f"{unfilled}, {counts.missing}/13 missing "
            "(see the qms_outline.md written above for detail)",
            soft_wrap=True,
        )
