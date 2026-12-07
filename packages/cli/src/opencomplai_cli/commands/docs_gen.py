"""`opencomplai docs generate` command."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from opencomplai_core.dossier import AnnexIVDossier
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse

import typer
from opencomplai_core.agent_report import plain_text
from opencomplai_core.frameworks import ISO_27090
from opencomplai_core.models import (
    AssessmentInput,
    CorroborationReport,
    EvalReport,
    ModelMetadata,
    ScanResult,
    SystemManifest,
    SystemState,
)
from opencomplai_core.system_state_store import load_state, state_record
from rich.markup import escape

from opencomplai_cli.agent_inventory_payload import agent_inventory_payload
from opencomplai_cli.commands._types import OutputFormat
from opencomplai_cli.commands.gaps import (
    _ATTESTATIONS_FILE_HELP,
    _ATTESTATIONS_REMOTE_HELP,
)
from opencomplai_cli.exit_codes import HARD_FAIL_EXIT_CODES
from opencomplai_cli.oversight_payload import oversight_payload

_ONLY_WITH_ISO_27090 = (
    " Local mode only, and only when the manifest's compliance_targets include "
    "ISO_IEC_27090, the framework the dossier evaluates."
)


def docs_generate_cmd(
    system_id: str = typer.Option(..., "--system-id"),
    commit_ref: str = typer.Option("HEAD", "--commit-ref"),
    intended_purpose: str = typer.Option("Not specified", "--intended-purpose"),
    provider_name: str = typer.Option("Unknown Provider", "--provider-name"),
    manifest_file: Path | None = typer.Option(
        None,
        "--manifest",
        "-m",
        help=(
            "Path to the system manifest written by `opencomplai init`. "
            "When set, the manifest's Section 2/3 fields are sent to the "
            "doc-generator so the dossier reflects the real system."
        ),
    ),
    scan_report_file: Path = typer.Option(
        Path("scan-report.json"),
        "--scan-report",
        help=(
            "Path to a CorroborationReport JSON file (written by "
            "`opencomplai check --scan`). When present, Section 5 scanner "
            "fields are populated. Absence stays honest — never fabricated."
        ),
    ),
    eval_report_file: Path = typer.Option(
        Path("eval-report.json"),
        "--eval-report",
        help=(
            "Path to an EvalReport JSON file (written by `opencomplai check "
            "--sample-set ...`). When present, eval-merged metrics are "
            "populated. Absence stays honest — never fabricated."
        ),
    ),
    output_dir: Path = typer.Option(Path("."), "--output-dir"),
    output: OutputFormat = typer.Option(OutputFormat.human, "--output", "-o"),
    push: bool = typer.Option(
        False,
        "--push/--no-push",
        help=(
            "Publish the generated dossier's envelope to the Opencomplai "
            "Premium Dashboard after generation (DG-10). Off by default. "
            "Requires OPENCOMPLAI_API_KEY and OPENCOMPLAI_DASHBOARD_URL, "
            "same as `opencomplai push`. Only applies when the dossier is "
            "produced by the local fallback (no OPENCOMPLAI_API_URL set) -- "
            "see module notes below."
        ),
    ),
    allow_incomplete: bool = typer.Option(
        False,
        "--allow-incomplete",
        help=(
            "Exit 0 even when the generated dossier fails Annex IV schema "
            "validation. Off by default: an invalid dossier is still "
            "written to disk (or persisted server-side in service-backed "
            "mode) so an auditor can see what failed, but the process exits "
            "2 (VALIDATION_FAIL) to fail CI closed. Pass this flag to "
            "restore the old always-exit-0 behaviour."
        ),
    ),
    render: list[str] = typer.Option(
        [],
        "--render",
        help=(
            "Also write the dossier as Markdown (md) and/or PDF (pdf) next "
            "to the JSON. Repeatable. Local fallback only; the exit code is "
            "unchanged."
        ),
    ),
    attestations_file: Path | None = typer.Option(
        None,
        "--attestations-file",
        help=_ATTESTATIONS_FILE_HELP + _ONLY_WITH_ISO_27090,
    ),
    attestations_remote: bool = typer.Option(
        False,
        "--attestations-remote",
        help=_ATTESTATIONS_REMOTE_HELP + _ONLY_WITH_ISO_27090,
    ),
) -> None:
    """Generate an Annex IV technical documentation dossier (REQ-DOC-001)."""
    from opencomplai_cli import main as _m

    bad_render = sorted(set(render) - {"md", "pdf"})
    if bad_render:
        _m.err_console.print(
            f"[red]Error:[/red] --render accepts 'md' or 'pdf', got: {', '.join(bad_render)}"
        )
        sys.exit(2)
    # HALT-WIRE / E-12(d): a HALTED_PENDING_REVIEW system refuses dossier
    # generation outright — no --force bypass. Resuming requires a signed
    # approval token via `opencomplai resume`.
    state_dir = _m._state_dir()
    if load_state(state_dir, system_id) == SystemState.HALTED_PENDING_REVIEW:
        record = state_record(state_dir, system_id) or {}
        _m.err_console.print(
            f"[red]Dossier generation refused:[/red] system {system_id} is "
            f"HALTED_PENDING_REVIEW since {record.get('changed_at', 'unknown')} "
            f"({record.get('reason', 'unspecified')}). Resume with "
            "'opencomplai resume --approval-token …'."
        )
        sys.exit(4)

    # Optional manifest passthrough so Section 2/3 inputs reach the generator.
    loaded_manifest: SystemManifest | None = None
    if manifest_file is not None:
        if not manifest_file.exists():
            _m.err_console.print(
                f"[red]Error:[/red] manifest file not found: {manifest_file}"
            )
            sys.exit(2)
        try:
            loaded_manifest = SystemManifest.model_validate_json(
                manifest_file.read_text(encoding="utf-8-sig")
            )
        except Exception as exc:
            _m.err_console.print(f"[red]Invalid manifest:[/red] {exc}")
            sys.exit(2)

    # D10: load the most recent scan/eval artifacts `check`/`scan` already
    # wrote to disk, if present. Absence stays honest — sections remain
    # exactly the placeholders they are today; never fabricated.
    scan_report: CorroborationReport | None = None
    if scan_report_file.exists():
        try:
            scan_report = CorroborationReport.model_validate(
                json.loads(scan_report_file.read_text(encoding="utf-8"))
            )
        except Exception as exc:
            _m.err_console.print(
                f"[yellow]Warning:[/yellow] failed to parse {scan_report_file}: "
                f"{escape(plain_text(str(exc)))}"
            )
    else:
        _m.console.print(
            f"[dim]No {scan_report_file} found — Section 5 scanner fields stay "
            "unpopulated (run 'opencomplai check --scan' first).[/dim]"
        )

    eval_report: EvalReport | None = None
    if eval_report_file.exists():
        try:
            eval_report = EvalReport.model_validate(
                json.loads(eval_report_file.read_text(encoding="utf-8"))
            )
        except Exception as exc:
            _m.err_console.print(
                f"[yellow]Warning:[/yellow] failed to parse {eval_report_file}: "
                f"{escape(plain_text(str(exc)))}"
            )
    else:
        _m.console.print(
            f"[dim]No {eval_report_file} found — eval-merged metrics stay "
            "unpopulated (run 'opencomplai check --sample-set ...' first).[/dim]"
        )

    payload: dict = {
        "system_id": system_id,
        "commit_ref": commit_ref,
        "intended_purpose": intended_purpose,
        "provider_name": provider_name,
        "allow_incomplete": allow_incomplete,
    }
    if loaded_manifest is not None:
        payload.update(
            {
                "high_risk_presumption": loaded_manifest.high_risk_presumption,
                "training_data_description": loaded_manifest.training_data_description,
                "model_architecture": loaded_manifest.model_architecture,
                "performance_metrics": loaded_manifest.performance_metrics,
                "known_limitations": loaded_manifest.known_limitations,
                "human_oversight_measures": loaded_manifest.human_oversight_measures,
                "monitoring_approach": loaded_manifest.monitoring_approach,
                "incident_response_procedure": loaded_manifest.incident_response_procedure,
                "metrics_appropriateness_rationale": loaded_manifest.metrics_appropriateness_rationale,
                "lifecycle_changes": loaded_manifest.lifecycle_changes,
                "change_log_reference": loaded_manifest.change_log_reference,
                "harmonised_standards": loaded_manifest.harmonised_standards,
                "alternative_solutions": loaded_manifest.alternative_solutions,
                "eu_declaration_of_conformity_ref": loaded_manifest.eu_declaration_of_conformity_ref,
                "post_market_monitoring_plan_ref": loaded_manifest.post_market_monitoring_plan_ref,
                "post_market_monitoring_summary": loaded_manifest.post_market_monitoring_summary,
                **oversight_payload(loaded_manifest),
                **agent_inventory_payload(loaded_manifest),
            }
        )
    if scan_report is not None:
        payload["corroboration_report"] = scan_report.model_dump(mode="json")
    if eval_report is not None:
        payload["eval_report"] = eval_report.model_dump(mode="json")

    try:
        status, data = _m._call_service("/v1/docs/generate", payload)
        if status >= 400:
            _m.err_console.print(f"[red]Service error ({status}):[/red] {data}")
            sys.exit(2 if status == 422 else 3)
        if output == OutputFormat.json:
            _m.console.print_json(json.dumps(data))
        else:
            valid_marker = (
                "[green]valid[/green]"
                if data.get("schema_valid")
                else "[red]invalid[/red]"
            )
            _m.console.print("\n[bold]Annex IV Dossier Generated[/bold]")
            _m.console.print(f"  dossier_id:      {data.get('dossier_id')}")
            _m.console.print(f"  bundle_checksum: {data.get('bundle_checksum')}")
            _m.console.print(f"  schema:          {valid_marker}")
            _m.console.print(f"  duration_ms:     {data.get('duration_ms')}")
        # HIGH-risk guardrail: warn loudly when section2_complete=false
        if data.get("section2_complete") is False:
            _m.err_console.print(
                "[yellow]WARN:[/yellow] section2_complete=false — "
                "HIGH risk classification requires populated Section 2 "
                "(training_data_description, model_architecture) before audit. "
                "Re-run with --manifest pointing to a fully populated manifest."
            )
        if push:
            # DG-10: --push is only wired for the local-fallback branch
            # below, which has the full AnnexIVDossier object needed to
            # build a dossier_envelope. The doc-generator service response
            # handled here carries only dossier_id/bundle_checksum/etc --
            # not enough to reshape into an envelope -- so say so honestly
            # rather than silently doing nothing.
            _m.err_console.print(
                "[yellow]Warning:[/yellow] --push has no effect when "
                "OPENCOMPLAI_API_URL routes generation through the "
                "doc-generator service; its own pipeline handles dashboard "
                "persistence separately. --push applies to the local "
                "fallback (unset OPENCOMPLAI_API_URL)."
            )
        if render:
            _m.err_console.print(
                "[yellow]Warning:[/yellow] --render needs local mode (unset "
                "OPENCOMPLAI_API_URL); no Markdown or PDF was written."
            )
        _m._warn_attestations_unused(
            attestations_file,
            attestations_remote,
            "OPENCOMPLAI_API_URL routes generation through the service (unset it "
            "for local mode)",
        )
        if loaded_manifest is not None and ISO_27090 in (
            loaded_manifest.compliance_targets or []
        ):
            _m.err_console.print(
                f"[yellow]Warning:[/yellow] {ISO_27090} is a target, but the "
                "cybersecurity section needs local mode (unset "
                "OPENCOMPLAI_API_URL); the dossier made by the service has no such "
                "section."
            )
        sys.exit(0)
    except ConnectionError:
        pass

    # Local fallback
    try:
        from opencomplai_core.dossier import validate_dossier_schema
        from opencomplai_core.dossier_generator import generate_dossier
        from opencomplai_core.dossier_render import write_renders
        from opencomplai_core.engine import assess as _assess

        manifest = (
            loaded_manifest.model_copy(update={"commit_ref": commit_ref})
            if loaded_manifest is not None
            else SystemManifest(
                system_id=system_id,
                intended_purpose=intended_purpose,
                compliance_target="EU_AI_ACT",
                high_risk_presumption=False,
                commit_ref=commit_ref,
            )
        )
        risk_result = _assess(
            AssessmentInput(
                model=ModelMetadata(
                    name=system_id,
                    version=commit_ref,
                    modality="text",
                    use_case=intended_purpose,
                    deployment_context="production",
                )
            )
        )
        # The cybersecurity section is built from the ISO_IEC_27090 report, so
        # evaluate that target only when the manifest asks for it.
        framework_reports = None
        if ISO_27090 in (manifest.compliance_targets or []):
            today = datetime.now(UTC).date()
            manifest, _ = _m._with_attestations(
                manifest,
                [ISO_27090],
                file_flag=attestations_file,
                remote_flag=attestations_remote,
                repo_root=Path("."),
                today=today,
            )
            framework_reports = _m._evaluate_targets_or_exit(
                manifest,
                [ISO_27090],
                commit_ref=commit_ref,
                risk_result=risk_result,
                corroboration_report=scan_report,
                eval_report=eval_report,
                today=today,
            )
        else:
            _m._warn_attestations_unused(
                attestations_file,
                attestations_remote,
                f"the manifest's compliance_targets do not include {ISO_27090}",
            )
        dossier = generate_dossier(
            manifest,
            risk_result,
            provider_name=provider_name,
            eval_report=eval_report,
            corroboration_report=scan_report,
            framework_reports=framework_reports,
        )
        # A declared high_risk_presumption must gate schema validation the
        # same way the doc-generator service does (see its main.py) — the
        # dossier alone only carries the assess()-derived risk_class, not
        # the manifest's presumption, so this must be passed explicitly or
        # a presumed-high manifest with a non-matching purpose can report
        # "schema: valid" locally while the service reports it invalid.
        schema_valid = validate_dossier_schema(
            dossier, presumed_high=manifest.high_risk_presumption
        )

        output_dir.mkdir(parents=True, exist_ok=True)
        out_file = output_dir / f"dossier_{dossier.dossier_id}.json"
        try:
            out_file.write_text(dossier.model_dump_json(indent=2), encoding="utf-8")
        except BaseException:
            out_file.unlink(missing_ok=True)
            raise
        try:
            rendered = write_renders(
                dossier, output_dir, render, schema_valid=schema_valid
            )
        except ImportError as exc:
            # JSON (and any Markdown) are already on disk; fail after them.
            _m.err_console.print(f"[red]Error:[/red] {exc}")
            sys.exit(1)

        if output == OutputFormat.json:
            _m.console.print_json(dossier.model_dump_json(indent=2))
        else:
            valid_marker = (
                "[green]valid[/green]" if schema_valid else "[red]invalid[/red]"
            )
            _m.console.print("\n[bold]Annex IV Dossier Generated (local)[/bold]")
            _m.console.print(f"  dossier_id:      {dossier.dossier_id}")
            _m.console.print(f"  bundle_checksum: {dossier.bundle_checksum}")
            _m.console.print(f"  schema:          {valid_marker}")
            _m.console.print(f"  output:          {out_file}")
            for path in rendered:
                _m.console.print(f"  rendered:        {path}")
        # HIGH-risk guardrail: warn loudly when section2_complete=false
        if not dossier.section2_complete:
            _m.err_console.print(
                "[yellow]WARN:[/yellow] section2_complete=false — "
                "HIGH risk classification requires populated Section 2 "
                "(training_data_description, model_architecture) before audit. "
                "Re-run with --manifest pointing to a fully populated manifest."
            )
        if push and not _push_dossier_envelope(
            dossier, repo_dir=out_file.resolve().parent
        ):
            sys.exit(3)
        # Fail-closed dossier gate (D-2): the file above is always written
        # first so an auditor can see what failed, but an invalid dossier
        # must not report success unless the caller explicitly opted into
        # the old always-exit-0 behaviour via --allow-incomplete.
        if not schema_valid and not allow_incomplete:
            sys.exit(HARD_FAIL_EXIT_CODES[ScanResult.VALIDATION_FAIL])
        sys.exit(0)
    except Exception as exc:
        _m.err_console.print(f"[red]Dossier generation failed:[/red] {exc}")
        sys.exit(1)


def _push_dossier_envelope(dossier: AnnexIVDossier, *, repo_dir: Path) -> bool:
    """
    DG-10: shape *dossier* into a ``dossier_envelope`` and POST it to the
    dashboard, mirroring ``opencomplai push``'s own env contract and exit
    semantics (0 success / 3 otherwise) — used by ``docs generate --push``.

    Returns ``True`` on a successful publish (HTTP 200/201), ``False`` on
    any failure (missing env vars, non-2xx status, network error) — the
    caller maps that straight onto exit code 3, same as
    ``commands.push.run_push``/``run_push_dossier``.
    """
    from opencomplai_cli import main as _m
    from opencomplai_cli.publish import (
        prepare_dossier_envelope,
        publish_dossier_envelope,
        schema_violation_hint,
    )

    api_key = os.environ.get("OPENCOMPLAI_API_KEY", "")
    dashboard_url = os.environ.get("OPENCOMPLAI_DASHBOARD_URL", "").rstrip("/")
    if not api_key or not dashboard_url:
        _m.err_console.print(
            "[red]Error:[/red] --push requires OPENCOMPLAI_API_KEY and "
            "OPENCOMPLAI_DASHBOARD_URL to both be set."
        )
        return False

    parsed_url = urlparse(dashboard_url)
    if parsed_url.scheme == "http" and parsed_url.hostname not in (
        "localhost",
        "127.0.0.1",
    ):
        _m.err_console.print(
            f"[yellow]Warning:[/yellow] OPENCOMPLAI_DASHBOARD_URL ({dashboard_url}) "
            "uses plain http -- the API key will be sent unencrypted over the network. "
            "Use https unless this is local development."
        )

    prepared = prepare_dossier_envelope(
        dossier.model_dump(mode="json"), commit_env=os.environ, repo_dir=repo_dir
    )
    envelope = {
        "system_id": prepared.get("system_id", "unknown"),
        "artifact": prepared,
        "signature": "",
    }
    status, data = publish_dossier_envelope(dashboard_url, api_key, envelope)

    if status in (200, 201):
        outcome = str(data.get("outcome", "accepted" if status == 201 else "replayed"))
        _m.console.print(f"[green]Dossier push {outcome}.[/green]")
        _m.console.print(f"  content_hash: {data.get('content_hash', '')}")
        return True

    _m.err_console.print(f"[red]Dossier push failed ({status}):[/red] {data}")
    if hint := schema_violation_hint(data):
        _m.err_console.print(hint, soft_wrap=True)
    return False
