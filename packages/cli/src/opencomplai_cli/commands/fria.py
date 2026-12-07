"""`opencomplai fria generate` command."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import typer
from opencomplai_core.agent_report import plain_text
from opencomplai_core.compliance_checker.models import ComplianceCheckerResult
from opencomplai_core.engine import assess
from opencomplai_core.fria import generate_fria, render_fria_markdown
from opencomplai_core.gap_report import build_gap_report
from opencomplai_core.models import AssessmentInput, ModelMetadata, SystemManifest
from rich.markup import escape

from opencomplai_cli.commands._types import OutputFormat


def fria_generate_cmd(
    manifest_file: Path = typer.Option(
        Path("system-manifest.json"),
        "--manifest",
        "-m",
        help="Path to system manifest JSON file",
    ),
    commit_ref: str = typer.Option("HEAD", "--commit-ref", help="Git commit reference"),
    checker_report_file: Path | None = typer.Option(
        None,
        "--checker-report",
        help=(
            "Path to a checker JSON report (written by `opencomplai checker "
            "--export-json ...`). Defaults to the manifest's own "
            "checker_session.report_json_path when set. When neither is "
            "available, Art. 27(1)(c) stays honestly unpopulated."
        ),
    ),
    repo_root: Path = typer.Option(
        Path("."),
        "--repo-root",
        help="Repository root for the Art. 27 control-register probe (provider_fria)",
    ),
    output_dir: Path = typer.Option(Path("./fria"), "--output-dir"),
    output: OutputFormat = typer.Option(OutputFormat.human, "--output", "-o"),
) -> None:
    """Draft an Art. 27 fundamental rights impact assessment (D-1, CP-14).

    Populates Art. 27(1)(a)-(f) from the system manifest, the checker's own
    persisted session/obligations when one was run, and the Art. 27 row
    `opencomplai gaps` already computes (CP-6's control-register wiring) --
    not just CP-6's fill-in-only template. A point with no real data behind
    it is labelled "not captured", never fabricated.
    """
    from opencomplai_cli import main as _m

    if not manifest_file.exists():
        _m.err_console.print(
            f"[red]Error:[/red] manifest file not found: {manifest_file}"
        )
        _m.err_console.print("Run [bold]opencomplai init[/bold] first.")
        sys.exit(2)
    try:
        manifest = SystemManifest.model_validate(
            json.loads(manifest_file.read_text(encoding="utf-8-sig"))
        )
    except Exception as e:
        _m.err_console.print(f"[red]Validation error:[/red] {e}")
        sys.exit(2)

    # The checker persists its own session/obligations as a plain
    # ComplianceCheckerResult JSON export (opencomplai checker --export-json,
    # or the file `opencomplai init --interactive` writes and references via
    # manifest.checker_session.report_json_path) -- read it the same way,
    # no new storage mechanism.
    resolved_checker_path = checker_report_file
    if resolved_checker_path is None and manifest.checker_session is not None:
        candidate = manifest.checker_session.report_json_path
        if candidate:
            resolved_checker_path = Path(candidate)

    checker_result: ComplianceCheckerResult | None = None
    if resolved_checker_path is not None:
        if resolved_checker_path.exists():
            try:
                checker_result = ComplianceCheckerResult.model_validate_json(
                    resolved_checker_path.read_text(encoding="utf-8")
                )
            except Exception as exc:
                _m.err_console.print(
                    f"[yellow]Warning:[/yellow] failed to parse checker report "
                    f"{escape(plain_text(str(resolved_checker_path)))}: "
                    f"{escape(plain_text(str(exc)))}"
                )
        else:
            _m.console.print(
                f"[dim]No checker report found at {resolved_checker_path} -- "
                "Art. 27(1)(c) stays unpopulated (run 'opencomplai checker' "
                "first, or pass --checker-report).[/dim]"
            )

    # Control register: the Art. 27 row CP-6 already wires into gaps.json
    # (obligation 'fria' + artifact probe 'provider_fria', worst-status-wins).
    resolved_repo_root = repo_root.resolve()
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
    report = build_gap_report(
        system_id=manifest.system_id,
        commit_ref=commit_ref,
        risk_result=risk_result,
        repo_root=resolved_repo_root,
    )
    gap_row = next((r for r in report.articles if r.article == "Art. 27"), None)

    document = generate_fria(manifest, gap_row=gap_row, checker_result=checker_result)

    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / f"fria_{document.fria_id}.json"
    md_path = output_dir / f"fria_{document.fria_id}.md"
    json_path.write_text(document.model_dump_json(indent=2), encoding="utf-8")
    md_path.write_text(render_fria_markdown(document), encoding="utf-8")

    if output == OutputFormat.json:
        _m.console.print_json(document.model_dump_json(indent=2))
        return

    _m.console.print(
        "\n[bold]Fundamental Rights Impact Assessment Draft (Art. 27)[/bold]"
    )
    _m.console.print(f"  fria_id:   {document.fria_id}")
    _m.console.print(
        f"  populated: {document.populated_point_count}/{document.total_points} points"
    )
    _m.console.print(f"  json:      {json_path}")
    _m.console.print(f"  markdown:  {md_path}")
    for point in document.points:
        marker = (
            "[green]populated[/green]"
            if point.populated
            else "[yellow]not captured[/yellow]"
        )
        _m.console.print(f"    ({point.point}) {marker} -- source: {point.source}")
