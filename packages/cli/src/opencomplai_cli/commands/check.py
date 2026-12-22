"""`opencomplai check` command and the artifact helpers behind it."""

from __future__ import annotations

import json
import os
import sys
import time
import uuid
from datetime import UTC, date, datetime
from pathlib import Path

import typer
from opencomplai_core.acceptance import (
    ART6_CONTROL,
    CLASSIFICATION_ACCEPTANCE,
    apply_acceptance,
    evaluate_record,
    record_path,
    trusted_key_ids_from_env,
)
from opencomplai_core.compliance_checker import CHECKER_VERDICTS
from opencomplai_core.control_assessment import build_controls_block
from opencomplai_core.deployer_pack import with_pack_summary
from opencomplai_core.engine import assess
from opencomplai_core.eval_engine import run_evals
from opencomplai_core.exemption_gap import apply_exemption_gate
from opencomplai_core.frameworks import (
    EU_AI_ACT,
    eu_in_scope,
    gate_failures,
    gate_results,
)
from opencomplai_core.gap_report import no_session_hint
from opencomplai_core.models import (
    AssessmentInput,
    CorroborationReport,
    EvalReport,
    EvalSummary,
    ModelMetadata,
    RiskLevel,
    ScanResult,
    ScanStatusArtifact,
    ScanSummary,
    SystemManifest,
)
from opencomplai_core.nist_rmf_report import build_nist_rmf_report
from opencomplai_core.regulatory_timeline import timeline_lines, today_utc
from opencomplai_core.roles import effective_roles
from opencomplai_core.scan_engine import scan_summary_from_report
from opencomplai_core.state_machine import TRAP_DETECTED_EVENT, transition
from opencomplai_core.system_state_store import load_state, save_state
from rich.markup import escape

from opencomplai_cli import __version__, coverage_notice, leads
from opencomplai_cli.agent_inventory_payload import agent_inventory_payload
from opencomplai_cli.commands._types import FailOnLevel, OutputFormat
from opencomplai_cli.commands.gaps import (
    _ATTESTATIONS_FILE_HELP,
    _ATTESTATIONS_REMOTE_HELP,
    _CUSTOM_PACK_HELP,
    _note_attested_unchecked,
)
from opencomplai_cli.exit_codes import HARD_FAIL_EXIT_CODES
from opencomplai_cli.inputs import load_manifest, read_json_file
from opencomplai_cli.oversight_payload import oversight_payload
from opencomplai_cli.summaries_emit import resolve_register


def _get_install_id() -> str:
    from opencomplai_cli import main as _m

    cfg = _m._load_config()
    return cfg.get("install_id", str(uuid.uuid4()))


# Change-context values that trip the Article 25 substantial-modification
# trap — kept in lockstep with the identical literal check in the
# risk-engine service (services/risk-engine/src/opencomplai_risk_engine/
# main.py, classify_risk) so the local `check` path and the service path
# agree on what counts as a substantial modification.
_SUBSTANTIAL_MODIFICATION_CONTEXTS = frozenset(
    {"model_retrain", "purpose_change", "capability_extension"}
)


def _answers_from_change_context(change_context: str | None) -> dict[str, bool]:
    """Derive `AssessmentInput.answers` from a `--change-context` value.

    Mirrors the risk-engine's `classify_risk` derivation exactly (FINDING
    48.2) so a locally-run `check` and a service-backed one trip
    EU_AIA_ART25_MODIFICATION_TRAP under the same conditions.
    """
    if change_context in _SUBSTANTIAL_MODIFICATION_CONTEXTS:
        return {"substantial_modification": True}
    return {}


def _controls_from_risk(
    risk_class: str, trap_detected: bool, profiling_detected: bool
) -> list[str]:
    controls: list[str] = []
    if trap_detected:
        controls.append("EU_AIA_ART25_MODIFICATION_TRAP")
    if profiling_detected:
        controls.append("EU_AIA_ART6_PROFILING")
    if risk_class in ("high", "unacceptable"):
        controls.append("EU_AIA_ART6_HIGH_RISK")
    return controls


def _result_from_local(risk_result) -> tuple[ScanResult, list[str]]:
    failed_ids = [r.rule_id for r in risk_result.rule_results if not r.passed]
    if "EU_AIA_ART25_MODIFICATION_TRAP" in failed_ids:
        return ScanResult.TRAP_DETECTED, failed_ids
    if risk_result.risk_level == RiskLevel.UNACCEPTABLE:
        return ScanResult.POLICY_BLOCK, failed_ids
    if risk_result.rules_failed > 0:
        return ScanResult.CONTROL_FAIL, failed_ids
    return ScanResult.PASS, failed_ids


# Checker verdicts `check` enforces, and the result + control each one fails.
_VERDICT_FAILURES: dict[str, tuple[ScanResult, str]] = {
    "prohibited_practice": (ScanResult.POLICY_BLOCK, "EU_AIA_ART5_UNACCEPTABLE"),
    "high_risk_ai_system": (ScanResult.CONTROL_FAIL, "EU_AIA_ART6_HIGH_RISK"),
}


# Results a verdict may raise, by severity. TRAP_DETECTED and VALIDATION_FAIL
# are absent on purpose: a verdict never replaces them.
_VERDICT_RAISABLE_RANK = {
    ScanResult.PASS: 0,
    ScanResult.DEGRADED_COMPLETE: 0,
    ScanResult.CONTROL_FAIL: 1,
    ScanResult.POLICY_BLOCK: 2,
}


def _apply_checker_verdict(
    artifact: ScanStatusArtifact, manifest: SystemManifest
) -> tuple[ScanStatusArtifact, bool]:
    """Fail the artifact on a prohibited or high-risk applicability verdict.

    The EU rules only keyword-match `intended_purpose`, so a system the
    checker classified prohibited or high-risk would otherwise pass. The
    verdict comes from `checker_session.verdict`; a 0.7.0 manifest wrote it
    into `intended_purpose` instead, which is still honoured with a warning.
    Only ever escalates the result. Returns `(artifact, escalated)`, with
    `escalated` True when the verdict is prohibited or high-risk.
    """
    from opencomplai_cli import main as _m

    cs = manifest.checker_session
    verdict = cs.verdict if cs is not None else None
    if manifest.intended_purpose in CHECKER_VERDICTS:
        _m.err_console.print(
            "[yellow]WARN:[/yellow] intended_purpose is the checker verdict "
            f"'{manifest.intended_purpose}', not a purpose. Replace it with what "
            "the system does so the EU rules can classify it."
        )
        verdict = verdict or manifest.intended_purpose
    if verdict not in _VERDICT_FAILURES:
        return artifact, False
    result, control = _VERDICT_FAILURES[verdict]
    if artifact.result not in _VERDICT_RAISABLE_RANK:
        return artifact, True
    if _VERDICT_RAISABLE_RANK[artifact.result] >= _VERDICT_RAISABLE_RANK[result]:
        result = artifact.result
    failed_controls = list(dict.fromkeys([*artifact.failed_controls, control]))
    return (
        artifact.model_copy(
            update={"result": result, "failed_controls": failed_controls}
        ),
        True,
    )


def _apply_committed_acceptance(
    artifact: ScanStatusArtifact,
    manifest: SystemManifest,
    repo_root: Path,
    human: bool,
) -> ScanStatusArtifact:
    """Honour a signed acceptance record committed under `repo_root`.

    Reads the repository only, never the home directory. Human output notes the
    outcome on stderr; an absent record prints nothing.
    """
    from opencomplai_cli import main as _m

    root = repo_root.resolve()
    path = record_path(root, manifest.system_id, CLASSIFICATION_ACCEPTANCE)
    status = evaluate_record(
        path,
        manifest,
        CLASSIFICATION_ACCEPTANCE,
        trusted_key_ids=trusted_key_ids_from_env(os.environ),
    )
    applied = apply_acceptance(artifact, status)
    if human and status.state == "valid" and status.record is not None:
        rec = status.record
        rel = escape(path.relative_to(root).as_posix())
        if ART6_CONTROL in artifact.failed_controls and (
            ART6_CONTROL not in applied.failed_controls
        ):
            _m.err_console.print(
                f"Accepted high-risk classification (record {rel}, "
                f"accepted_by {escape(rec['accepted_by'])}, accepted_at {escape(rec['accepted_at'])}); "
                "Art. 6 not counted as a failure.",
                soft_wrap=True,
            )
        else:
            _m.err_console.print(
                f"Acceptance record {rel} is valid but does not apply to this result.",
                soft_wrap=True,
            )
    elif human and status.state != "absent":
        _m.err_console.print(
            f"[yellow]WARN:[/yellow] acceptance record is {status.state} "
            f"({status.reason}); the high-risk classification still fails the check.",
            soft_wrap=True,
        )
    return applied


def _maybe_halt_system(system_id: str, commit_ref: str, reason: str) -> None:
    """HALT-WIRE / E-12(a): persist HALTED_PENDING_REVIEW when this `check`
    run hit a trap or an unresolved HIGH-risk corroboration gap, via the
    existing `state_machine.transition()` rule (RUNNING -> HALTED_PENDING_
    REVIEW on `trap_detected`). A system that is already halted (or in
    INCIDENT_MODE) is left untouched — `transition()` only allows this edge
    from RUNNING, so a repeat trigger is a silent no-op rather than
    clobbering the original halt record that a token will later be bound
    to."""
    from opencomplai_cli import main as _m

    state_dir = _m._state_dir()
    current_state = load_state(state_dir, system_id)
    result = transition(current_state, TRAP_DETECTED_EVENT)
    if not result.success:
        return
    save_state(
        state_dir, system_id, result.new_state, reason=reason, commit_ref=commit_ref
    )
    _m._emit_event(
        "system_halted",
        {"system_id": system_id, "commit_ref": commit_ref, "reason": reason},
    )
    _m.err_console.print(
        f"[bold red]System {system_id} HALTED_PENDING_REVIEW ({reason}). "
        "'opencomplai docs generate' is blocked until "
        "'opencomplai resume --approval-token …'.[/bold red]"
    )


def _exit_code(result: ScanResult, scan_mode: str) -> int:
    mapping = {
        ScanResult.PASS: 0,
        **HARD_FAIL_EXIT_CODES,
        ScanResult.DEGRADED_COMPLETE: 1 if scan_mode == "ci" else 0,
    }
    return mapping.get(result, 1)


def check_cmd(
    ctx: typer.Context,
    manifest_files: list[Path] | None = typer.Option(
        None,
        "--manifest",
        "-m",
        help=(
            "Path to system manifest JSON file (default: system-manifest.json). "
            "Repeatable, one system per manifest; globs are expanded by the CLI"
        ),
    ),
    commit_ref: str = typer.Option("HEAD", "--commit-ref", help="Git commit reference"),
    scan_mode: str = typer.Option("local", "--scan-mode", help="ci | local | airgap"),
    sample_set_file: Path | None = typer.Option(
        None,
        "--sample-set",
        help="Path to EvalSampleSet JSON for safety/bias/leakage evaluators",
    ),
    sign: bool = typer.Option(
        False,
        "--sign/--no-sign",
        help=(
            "Sign the status artifact. Needs a signing key (the key file from "
            "'opencomplai init' or SIGNING_KEY_PRIVATE); exits 2 without one"
        ),
    ),
    sign_if_available: bool = typer.Option(
        False,
        "--sign-if-available",
        help=(
            "Sign when a signing key is available; otherwise warn and write an "
            "unsigned artifact. --sign wins when both are given"
        ),
    ),
    run_code_scan: bool = typer.Option(
        False, "--scan", help="Run code corroboration scan (opt-in)"
    ),
    repo_root: Path = typer.Option(
        Path("."),
        "--repo-root",
        help=(
            "Repository root for the --scan code scan and the --with-gaps "
            "artifact path probes (Arts. 9/13/14/16/24/43)"
        ),
    ),
    oversight_log_path: Path | None = typer.Option(
        None, "--oversight-log", help="Oversight log to summarise (default: state dir)"
    ),
    agent_log: Path | None = typer.Option(
        None, "--agent-log", help="Agent decision log (default: agent-log.jsonl)"
    ),
    incident_register: Path | None = typer.Option(
        None,
        "--incident-register",
        help=(
            "Incident register to summarise (default: incident-register.json next "
            "to the manifest, else in --repo-root, else in the current folder)"
        ),
    ),
    oversight_evidence: bool = typer.Option(
        False,
        "--oversight-evidence",
        help=(
            "Let the Art. 14 agent row read Met when signed human review records "
            "(`agents review`) cover every logged approval-gated action"
        ),
    ),
    emit_scan_evidence: bool = typer.Option(True, "--emit-evidence/--no-emit-evidence"),
    scan_fail_on: FailOnLevel = typer.Option(
        FailOnLevel.none,
        "--fail-on",
        help=(
            "Gate on discrepancy severity (default: none). A detector or scan "
            "error always fails the check regardless of this setting."
        ),
    ),
    scan_baseline: Path | None = typer.Option(None, "--baseline"),
    strict: bool = typer.Option(
        False,
        "--strict",
        help="Exit 2 on unknown keys in the manifest instead of warning",
    ),
    with_gaps: bool = typer.Option(
        False,
        "--with-gaps",
        help="Attach a per-article gap_report to the artifact (additive, informational only)",
    ),
    change_context: str | None = typer.Option(
        None,
        "--change-context",
        help=(
            "Declared reason for this deployment's change, e.g. model_retrain | "
            "purpose_change | capability_extension. A recognized value trips the "
            "Article 25 substantial-modification trap (EU_AIA_ART25_MODIFICATION_TRAP, "
            "exit code 4) and freezes deployment pending HITL review."
        ),
    ),
    target: list[str] | None = typer.Option(
        None,
        "--target",
        help=(
            "Framework --with-gaps and --gate assess; repeat for several. "
            "Replaces the manifest's compliance_targets (else its "
            "compliance_target)."
        ),
    ),
    gate: list[str] | None = typer.Option(
        None,
        "--gate",
        help=(
            "Non-EU target framework whose Missing rows fail the check (exit 1); "
            "repeat for several. Replaces opencomplai.yaml's gate.frameworks."
        ),
    ),
    gate_fail_on: str | None = typer.Option(
        None,
        "--gate-fail-on",
        help=(
            "missing (default), partial or unverified: which rows of a gated "
            "framework fail. unverified also fails a row only an attestation can "
            "decide while it has no current attestation (none, or expired); NIST "
            "AI RMF rows never fail on being Unverified. Replaces "
            "opencomplai.yaml's gate.fail_on."
        ),
    ),
    attestations_file: Path | None = typer.Option(
        None, "--attestations-file", help=_ATTESTATIONS_FILE_HELP
    ),
    attestations_remote: bool = typer.Option(
        False, "--attestations-remote", help=_ATTESTATIONS_REMOTE_HELP
    ),
    custom_pack: Path | None = typer.Option(
        None, "--custom-pack", help=_CUSTOM_PACK_HELP
    ),
    require_exemption_record: bool = typer.Option(
        False,
        "--require-exemption-record",
        help=(
            "Opt-in: fail (exit 1) when the checker session relies on the "
            "Art. 6(3) derogation and no valid signed exemption record exists."
        ),
    ),
    output_dir: Path = typer.Option(
        Path("."),
        "--output-dir",
        help=(
            "Directory for compliance-artifact.json and the scan/eval sidecars "
            "(default: current directory)"
        ),
    ),
    report_junit: Path | None = typer.Option(
        None, "--report-junit", help="Also write a JUnit XML report of the verdict"
    ),
    sarif_output: Path | None = typer.Option(
        None,
        "--sarif-output",
        help="Also write SARIF 2.1.0 of the check verdict, not scan evidence",
    ),
    summary_md: Path | None = typer.Option(
        None, "--summary-md", help="Also write the Markdown job summary"
    ),
    output: OutputFormat = typer.Option(OutputFormat.human, "--output", "-o"),
) -> None:
    """
    Run a full compliance check against EU AI Act rules (PRD §12.4).

    Produces a signed ScanStatusArtifact appended to the evidence ledger.
    When OPENCOMPLAI_API_URL is set, orchestrates all services; otherwise
    uses the local engine with local artifact output.
    """
    from opencomplai_cli import main as _m
    from opencomplai_cli.commands.portfolio import expand_manifest_args, run_portfolio

    manifests = expand_manifest_args(manifest_files)
    if len(manifests) > 1:
        sys.exit(
            run_portfolio(
                dict(ctx.params),
                manifests,
                lambda **kw: ctx.invoke(check_cmd, ctx=ctx, **kw),
                ctx.command,
            )
        )
    manifest_file = manifests[0]

    if not manifest_file.exists():
        _m.err_console.print(
            f"[red]Error:[/red] manifest file not found: {manifest_file}"
        )
        _m.err_console.print("Run [bold]opencomplai init[/bold] first.")
        sys.exit(2)

    try:
        manifest = load_manifest(manifest_file, strict)
    except Exception as e:
        _m.err_console.print(f"[red]Manifest validation error:[/red] {e}")
        sys.exit(2)

    # Resolve once so the artifact, gap_report and halt record agree and never
    # carry the literal "HEAD".
    from opencomplai_cli import publish

    commit_ref = publish._resolve_commit_ref(commit_ref, os.environ, repo_dir=repo_root)

    # Fail before any pipeline step, ledger event or file write.
    from opencomplai_cli.check_signing import signing_key_available

    if (sign or sign_if_available) and not signing_key_available(_m._SIGNING_KEY):
        if sign:
            _m.err_console.print(
                "[red]Error:[/red] --sign needs a signing key. Run "
                "[bold]opencomplai init[/bold] or set SIGNING_KEY_PRIVATE "
                "(base64 PEM). Use --sign-if-available to write an unsigned "
                "artifact instead."
            )
            sys.exit(2)
        _m.err_console.print(
            "[yellow]Warning:[/yellow] no signing key (run [bold]opencomplai "
            "init[/bold] or set SIGNING_KEY_PRIVATE): the artifact will be unsigned."
        )
        sign_if_available = False

    targets = _m._resolve_targets_or_exit(
        manifest, target, _m._load_custom_pack_or_exit(custom_pack)
    )
    gate_frameworks, gate_fail_on = _m._resolve_gate(
        targets, gate, gate_fail_on, repo_root
    )
    # One date for the whole run, so no framework judges an expiry differently.
    today = datetime.now(UTC).date()
    manifest, bundle_status = _m._with_attestations(
        manifest,
        targets,
        file_flag=attestations_file,
        remote_flag=attestations_remote,
        repo_root=repo_root,
        today=today,
    )

    if not eu_in_scope(manifest, targets):
        _m.err_console.print(
            "[yellow]Note:[/yellow] EU AI Act not assessed: the manifest sets no "
            "compliance_target and its compliance_targets name no EU AI Act based "
            "framework. Add EU_AI_ACT to compliance_targets if this is an AI system."
        )
    if manifest.checker_session is None:
        if eu_in_scope(manifest, targets):
            _m.err_console.print(
                "[yellow]WARN:[/yellow] No checker session in manifest. Run "
                "[bold]opencomplai checker[/bold] or [bold]opencomplai init --interactive[/bold] "
                "for EU AI Act applicability guidance."
            )
        if with_gaps and EU_AI_ACT in targets:
            _m.err_console.print(f"[yellow]WARN:[/yellow] {no_session_hint()}")
    elif output == OutputFormat.human:
        cs = manifest.checker_session
        roles = effective_roles(manifest)
        role_text = (
            f"roles={', '.join(roles)}"
            if len(roles) > 1
            else f"role={''.join(roles) or 'unknown'}"
        )
        _m.console.print(
            f"[dim]Applicability checker:[/dim] session {cs.session_id[:8]}… "
            f"(v{cs.checker_version}, {role_text})"
        )

    install_id = _get_install_id()
    time.monotonic()

    api_available = bool(os.environ.get("OPENCOMPLAI_API_URL", "").strip())
    sample_set = _m._load_sample_set(sample_set_file, manifest)

    # Validate every input before anything is emitted, halted or written: a bad
    # framework_inputs entry or baseline exits 2 with no halt record or evidence.
    baseline_categories: list[str] | None = None
    if scan_baseline is not None:
        try:
            baseline_data = read_json_file(scan_baseline)
            baseline_categories = baseline_data.get("accepted_categories", [])
        except (OSError, ValueError, AttributeError) as e:
            _m.err_console.print(
                f"[red]Error:[/red] baseline {escape(str(scan_baseline))}: "
                f"{escape(str(e))}"
            )
            sys.exit(2)
    if with_gaps or gate_frameworks:
        _m._evaluate_targets_or_exit(
            manifest, targets, commit_ref=commit_ref, today=today
        )

    eval_summary, eval_failed, eval_hashes, eval_report = _m._run_pipeline_evals(
        manifest,
        commit_ref,
        sample_set,
        api_available,
        quiet=(output == OutputFormat.json),
    )

    scan_summary: ScanSummary | None = None
    scan_report: CorroborationReport | None = None
    scan_failed = False
    pre_scan_tree: tuple[str, bool] | None = None

    if run_code_scan:
        # Sample before the bootstrap writes .ocignore, so it is not stamped dirty.
        from opencomplai_cli.provenance import tree_provenance

        pre_scan_tree = tree_provenance(repo_root)
        scan_config = _m._bootstrap_ocignore(
            repo_root,
            ocignore_path=None,
            bootstrap=True,
            quiet=(output == OutputFormat.json),
        )
        _, scan_report, scan_hashes = _m._run_scan_corroboration(
            manifest,
            commit_ref,
            repo_root,
            emit_evidence=emit_scan_evidence,
            baseline_categories=baseline_categories,
            scan_config=scan_config,
            lead_areas=leads.lead_areas(False, False, False),
        )
        if leads.want_leads(False, False, False) and not leads.plugin_installed():
            _m.err_console.print(f"[dim]{leads.INSTALL_HINT}[/dim]", soft_wrap=True)
        scan_summary = scan_summary_from_report(scan_report)
        from opencomplai_cli import proposal_gate

        # Summary and fail-on gate only; the report keeps no gate row. Its
        # proposal_status is the one addition (sidecar only, never the artifact).
        tree = scan_report.source_tree_sha256 or None
        legacy_tree = scan_report.source_tree_sha256_legacy or None
        proposal_status = proposal_gate.proposal_status(
            manifest, repo_root, tree, legacy_tree_sha256=legacy_tree
        )
        scan_report.proposal_status = proposal_status
        if proposal_status == "stale":
            _m.err_console.print(
                "[yellow]Warning:[/yellow] the classification proposal no longer "
                "matches the code or manifest and is ignored for the gate. Run "
                "`opencomplai scan --propose`, then `opencomplai accept "
                "--proposal` to refresh it.",
                soft_wrap=True,
            )
        elif proposal_status == "confirmed" and (
            proposal_gate.proposal_lacks_tree_digest(repo_root)
        ):
            _m.err_console.print(
                "[dim]The confirmed proposal has no code digest, so it cannot be "
                "checked for staleness. Run `opencomplai scan --propose` to "
                "write one.[/dim]",
                soft_wrap=True,
            )
        scan_summary, gate_report = proposal_gate.apply_confirmed_proposal(
            scan_summary,
            scan_report,
            proposal_gate.confirmed_proposal_area(
                manifest, repo_root, tree, legacy_tree_sha256=legacy_tree
            ),
            baseline_categories,
        )
        eval_hashes = list(dict.fromkeys((eval_hashes or []) + scan_hashes))
        scan_failed = _m._scan_should_fail(
            gate_report, scan_fail_on, baseline_categories
        )
        incomplete = [*gate_report.scan_errors, *gate_report.detector_errors]
        if incomplete:
            shown = "; ".join(incomplete[:10])
            more = f" (+{len(incomplete) - 10} more)" if len(incomplete) > 10 else ""
            _m.err_console.print(
                "[red]Scan incomplete, which fails CODE_CORROBORATION_GAP:[/red] "
                f"{escape(shown)}{more}. See scan_errors and detector_errors in "
                "scan-report.json; raise a limit or exclude the path in .ocignore.",
                soft_wrap=True,
            )

    if api_available:
        artifact, risk_high = _m._run_service_check(
            manifest,
            commit_ref,
            scan_mode,
            install_id,
            eval_summary,
            eval_failed,
            eval_hashes,
            scan_summary=scan_summary,
            change_context=change_context,
        )
    else:
        artifact, risk_high = _run_local_check(
            manifest,
            commit_ref,
            scan_mode,
            install_id,
            eval_summary,
            eval_failed,
            eval_hashes,
            scan_summary=scan_summary,
            change_context=change_context,
        )
    if bundle_status is not None:
        artifact = artifact.model_copy(update={"attestation_bundle": bundle_status})

    if scan_failed and artifact.result == ScanResult.PASS:
        artifact = artifact.model_copy(update={"result": ScanResult.CONTROL_FAIL})
        artifact.failed_controls = list(
            dict.fromkeys([*artifact.failed_controls, "CODE_CORROBORATION_GAP"])
        )

    artifact, escalated = _apply_checker_verdict(artifact, manifest)
    risk_high |= escalated
    artifact = _apply_committed_acceptance(
        artifact, manifest, repo_root, output == OutputFormat.human
    )
    artifact, halt_suppressed = _m.apply_acceptance_gate(
        artifact,
        manifest,
        repo_root=repo_root,
        commit_ref=commit_ref,
        change_context=change_context,
        scan_mode=scan_mode,
        corroboration_report=scan_report,
        sample_set=sample_set,
        today=today,
    )
    artifact = apply_exemption_gate(
        artifact, manifest, repo_root=repo_root, require=require_exemption_record
    )

    # HALT-WIRE / E-12(a): halt trigger — trap always halts; an unresolved
    # HIGH-risk corroboration gap (--scan --fail-on ... failed) halts too,
    # even when the artifact result itself stays CONTROL_FAIL rather than
    # TRAP_DETECTED.
    if artifact.result == ScanResult.TRAP_DETECTED and not halt_suppressed:
        _maybe_halt_system(manifest.system_id, commit_ref, "trap_detected")
    elif risk_high and scan_failed:
        _maybe_halt_system(
            manifest.system_id, commit_ref, "high_risk_corroboration_failed"
        )

    uk_rows: list | None = None
    if with_gaps or gate_frameworks:
        gap_assessment_input = AssessmentInput(
            model=ModelMetadata(
                name=manifest.system_id,
                version=commit_ref,
                modality="text",
                use_case=manifest.intended_purpose,
                deployment_context=scan_mode,
            ),
            answers=_answers_from_change_context(change_context),
        )
        gap_risk_result = assess(gap_assessment_input)
        gap_eval_report = None
        if sample_set is not None:
            gap_eval_report = run_evals(
                manifest.system_id,
                commit_ref,
                sample_set.model_copy(update={"commit_ref": commit_ref}),
            )
        framework_reports = _m._evaluate_targets_or_exit(
            manifest,
            targets,
            commit_ref=commit_ref,
            risk_result=gap_risk_result,
            corroboration_report=scan_report,
            eval_report=gap_eval_report,
            repo_root=repo_root.resolve(),
            today=today,
            agent_log=(uk_log := _uk_agent_log(manifest, targets, agent_log)),
            oversight_evidence=(
                _load_oversight_evidence(manifest, oversight_log_path, agent_log)
                if oversight_evidence
                else None
            ),
        )
        _note_uk_agentic(framework_reports, output)
        _note_attested_unchecked(framework_reports)
        if "UK_AGENTIC" in framework_reports:
            uk_rows = list(framework_reports["UK_AGENTIC"].report.articles)
        if output == OutputFormat.human and "UK_AGENTIC" in framework_reports:
            _print_uk_agentic(
                framework_reports["UK_AGENTIC"],
                gated="UK_AGENTIC" in gate_frameworks,
                fail_on=gate_fail_on,
                not_evaluated=_uk_not_evaluated(manifest, today, uk_log),
            )

        # Opt-in gate, after HALT-WIRE and the checker verdict: failing rows
        # of gated frameworks follow the EU ids in failed_controls and only
        # ever turn PASS into CONTROL_FAIL. They never halt the system.
        for fw in gate_frameworks:
            framework_reports[fw] = framework_reports[fw].model_copy(
                update={"gated": True}
            )
        gate_failed = gate_failures(framework_reports, gate_frameworks, gate_fail_on)
        if gate_frameworks:
            artifact = artifact.model_copy(
                update={
                    "gates": gate_results(
                        framework_reports, gate_frameworks, gate_fail_on
                    )
                }
            )
        if gate_failed:
            artifact = artifact.model_copy(
                update={
                    "result": ScanResult.CONTROL_FAIL
                    if artifact.result == ScanResult.PASS
                    else artifact.result,
                    "failed_controls": list(
                        dict.fromkeys([*artifact.failed_controls, *gate_failed])
                    ),
                }
            )

        if with_gaps:
            gap_report = framework_reports[EU_AI_ACT].report
            uses_eu = eu_in_scope(manifest, targets)
            other_reports = [framework_reports[fw] for fw in targets if fw != EU_AI_ACT]
            if _m._vault_configured():
                derived_controls = _m._sync_controls_to_vault(
                    gap_report,
                    manifest,
                    quiet=(output == OutputFormat.json),
                    extra=other_reports,
                    include_eu=uses_eu,
                )
            else:
                # Without a vault the controls are still worked out and sent in
                # the artifact. Like the vault sync, a failure is a warning only
                # and leaves the block out.
                try:
                    derived_controls = _m._derive_controls(
                        gap_report, manifest, extra=other_reports, include_eu=uses_eu
                    )
                except Exception as exc:
                    derived_controls = None
                    if output != OutputFormat.json:
                        _m.err_console.print(
                            "[yellow]Warning:[/yellow] controls not worked out: "
                            f"{escape(str(exc))}"
                        )
            na_count = (
                len(getattr(gap_report, "not_applicable", None) or {}) if uses_eu else 0
            )
            if output == OutputFormat.human and na_count:
                _m.console.print(
                    f"[dim]Not applicable to this session: {na_count} article(s)[/dim]"
                )
            controls_block = (
                build_controls_block(derived_controls)
                if derived_controls is not None
                else None
            )
            nist_rmf_report = (
                build_nist_rmf_report(gap_report, _m._nist_attested(manifest), today)
                if "NIST_AI_RMF" in targets
                else None
            )
            # Exactly one EU AI Act target keeps today's artifact.
            legacy = targets == [EU_AI_ACT]
            artifact = artifact.model_copy(
                update={
                    "gap_report": gap_report if uses_eu else None,
                    "controls": controls_block,
                    "nist_rmf_report": nist_rmf_report,
                    "framework_reports": None
                    if legacy
                    else {fw: framework_reports[fw] for fw in targets},
                }
            )

    # Sign only now: the scan override, checker verdict, gate and --with-gaps
    # blocks above all change the bytes the signature has to cover.
    from opencomplai_cli.check_signing import stamp_artifact, with_input_hashes

    manifest_bytes = manifest_file.read_bytes() if manifest_file.is_file() else None
    artifact = stamp_artifact(
        artifact,
        now=datetime.now(UTC),
        manifest_bytes=manifest_bytes,
        repo_root=repo_root,
        tree=pre_scan_tree,
    )
    if not api_available:
        # Local mode: tie the verdict to the files this run read or wrote.
        artifact = with_input_hashes(
            artifact,
            manifest_bytes=manifest_bytes,
            scan_report=scan_report,
            eval_report=eval_report,
        )
    # Before signing, so the signature covers the packs and other summaries.
    artifact = with_pack_summary(artifact, repo_root / "deployer-pack")
    incident_register = resolve_register(
        incident_register,
        [manifest_file.parent, repo_root, Path(".")],
        lambda m: _m.err_console.print(
            f"[yellow]WARN:[/yellow] {escape(m)}; no incident summary"
        ),
    )
    artifact = _m.with_summaries(
        artifact,
        manifest=manifest,
        repo_root=repo_root,
        scan_report=scan_report,
        oversight_log=oversight_log_path,
        agent_log=agent_log,
        incident_register=incident_register,
        warn=lambda m: _m.err_console.print(f"[yellow]WARN:[/yellow] {m}"),
        **({"uk_rows": uk_rows} if uk_rows is not None else {}),
    )
    artifact = _sign_artifact(artifact, sign or sign_if_available, strict=sign)

    if api_available:
        # Step 8 — append the final artifact to the ledger
        _m._emit_event(
            "scan_status_artifact",
            json.loads(artifact.model_dump_json()),
        )

    # Write artifact to disk for CI consumption
    artifact_path = output_dir / "compliance-artifact.json"
    output_dir.mkdir(parents=True, exist_ok=True)
    artifact_path.write_text(artifact.model_dump_json(indent=2), encoding="utf-8")

    # D10 sidecars: full scan/eval reports beside the compact artifact, so
    # `opencomplai docs generate` can pick up the most recent evidence.
    _m._write_sidecar_reports(
        scan_report,
        eval_report,
        quiet=(output == OutputFormat.json),
        output_dir=output_dir,
    )

    if report_junit or sarif_output or summary_md:
        from opencomplai_cli.report_outputs import write_check_reports
        from opencomplai_cli.signing_identity import signer_key_id

        write_check_reports(
            json.loads(artifact.model_dump_json()),
            signer_key_id=signer_key_id(_m._SIGNING_KEY) if artifact.signature else "",
            junit=report_junit,
            sarif=sarif_output,
            summary_md=summary_md,
            location_uri=manifest_file.as_posix(),
            tool_version=__version__,
            warn=lambda m: _m.err_console.print(f"[yellow]WARN:[/yellow] {escape(m)}"),
        )

    # After every report file is closed: the next scan digest then skips them.
    from opencomplai_cli.provenance import record_written_files

    record_written_files(
        repo_root,
        artifact_path,
        output_dir / "scan-report.json",
        output_dir / "eval-report.json",
        report_junit,
        sarif_output,
        summary_md,
    )

    if output == OutputFormat.json:
        _m.console.print_json(artifact.model_dump_json(indent=2))
    else:
        _m._print_artifact_human(artifact, str(artifact_path), eval_report=eval_report)
        if scan_report is not None:
            leads.render_leads(_m.console, scan_report, _m._INTENT_AREA_LABELS)
            for line in coverage_notice.notice_lines(scan_report):
                _m.console.print(line, soft_wrap=True)

    sys.exit(_m._exit_code(artifact.result, scan_mode))


def _run_service_check(
    manifest: SystemManifest,
    commit_ref: str,
    scan_mode: str,
    install_id: str,
    eval_summary: EvalSummary | None = None,
    eval_failed: list[str] | None = None,
    eval_hashes: list[str] | None = None,
    scan_summary: ScanSummary | None = None,
    change_context: str | None = None,
) -> tuple[ScanStatusArtifact, bool]:
    """Full 10-step orchestration via gateway services (PRD §12.4).

    Returns `(artifact, risk_high)` — `risk_high` is True when risk-engine
    classified this system HIGH risk (HALT-WIRE / E-12(a) needs this
    alongside the corroboration-scan gate, independently of `artifact.result`,
    which folds HIGH risk into CONTROL_FAIL rather than keeping it visible).
    """
    from opencomplai_cli import main as _m

    start_ms = time.monotonic()
    evidence_hashes: list[str] = []
    pending_verifications_count = 0

    # Step 1 — emit compliance_check_started
    evt_id = _m._emit_event(
        "compliance_check_started",
        {
            "install_id": install_id,
            "system_id": manifest.system_id,
            "commit_ref": commit_ref,
            "scan_mode": scan_mode,
        },
    )
    if evt_id:
        evidence_hashes.append(evt_id)

    # Step 2 — validate manifest
    try:
        status, _val_data = _m._call_service(
            "/v1/manifests/validate",
            {
                "system_id": manifest.system_id,
                "intended_purpose": manifest.intended_purpose,
                "compliance_target": manifest.compliance_target,
                "high_risk_presumption": manifest.high_risk_presumption,
                "commit_ref": commit_ref,
                **(
                    {"compliance_targets": manifest.compliance_targets}
                    if manifest.compliance_targets
                    else {}
                ),
                **(
                    {
                        "framework_inputs": {
                            fw: fi.model_dump(mode="json")
                            for fw, fi in manifest.framework_inputs.items()
                        }
                    }
                    if manifest.framework_inputs
                    else {}
                ),
            },
        )
        if status >= 400:
            return (
                _finalize_artifact(
                    install_id,
                    manifest.system_id,
                    commit_ref,
                    scan_mode,
                    ScanResult.VALIDATION_FAIL,
                    ["MANIFEST_INVALID"],
                    [],
                    "sha256:validation_failed",
                    0,
                    int((time.monotonic() - start_ms) * 1000),
                ),
                False,
            )
    except ConnectionError as exc:
        _m.err_console.print(f"[red]Service error:[/red] {exc}")
        sys.exit(3)

    # Step 3 — classify risk
    try:
        status, risk_data = _m._call_service(
            "/v1/risk/classify",
            {
                "system_id": manifest.system_id,
                "intended_purpose": manifest.intended_purpose,
                "change_context": change_context,
            },
        )
        if status >= 400:
            return (
                _finalize_artifact(
                    install_id,
                    manifest.system_id,
                    commit_ref,
                    scan_mode,
                    ScanResult.VALIDATION_FAIL,
                    [],
                    evidence_hashes,
                    "sha256:classify_failed",
                    0,
                    int((time.monotonic() - start_ms) * 1000),
                ),
                False,
            )
    except ConnectionError as exc:
        _m.err_console.print(f"[red]Service error:[/red] {exc}")
        sys.exit(3)

    trap_detected = risk_data.get("trap_detected", False)
    profiling_detected = risk_data.get("profiling_detected", False)
    risk_class = risk_data.get("risk_class", "minimal")
    risk_high = risk_class == "high"
    rationale_hash = risk_data.get("rationale_hash", "sha256:unknown")
    # FINDING 48.5: risk_data["evidence_event_id"] is a locally-fabricated
    # request digest ("evt_sha256:<sha256 of the request payload>") minted by
    # the risk-engine's classify_risk — it is never written to the evidence
    # ledger, so it is not a ledger event id or evidence hash. It must not be
    # appended to `evidence_hashes`, which lands verbatim in the SIGNED
    # ScanStatusArtifact and would misrepresent a request digest as audit
    # evidence.

    # Step 4 — trap gate
    if trap_detected:
        trap_evt = _m._emit_event(
            "trap_detected",
            {
                "system_id": manifest.system_id,
                "commit_ref": commit_ref,
                "reason_code": "SUBSTANTIAL_MODIFICATION",
                "risk_class": risk_class,
            },
        )
        if trap_evt:
            evidence_hashes.append(trap_evt)
        return (
            _finalize_artifact(
                install_id,
                manifest.system_id,
                commit_ref,
                scan_mode,
                ScanResult.TRAP_DETECTED,
                _controls_from_risk(risk_class, trap_detected, profiling_detected),
                evidence_hashes,
                rationale_hash,
                0,
                int((time.monotonic() - start_ms) * 1000),
            ),
            risk_high,
        )

    # Step 5 — derive failed controls
    failed_controls = _controls_from_risk(risk_class, trap_detected, profiling_detected)
    if eval_failed:
        failed_controls = list(dict.fromkeys(failed_controls + eval_failed))
    if eval_hashes:
        evidence_hashes.extend(eval_hashes)

    # Step 6 — verify claims
    try:
        status, verify_data = _m._call_service(
            "/v1/verify/claims",
            {
                "system_id": manifest.system_id,
                "claim_ref": f"{manifest.system_id}:manifest",
                "source_ref": "offline://manifest",
                "expected_value": manifest.intended_purpose,
            },
        )
        outcome = verify_data.get("outcome", "pending")
        if outcome == "pending":
            pending_verifications_count += 1
        task_id = verify_data.get("task_id", "")
        if task_id:
            evidence_hashes.append(task_id)
    except Exception:
        pending_verifications_count += 1

    # Step 7 — generate dossier
    dossier_ok = True
    try:
        status, doc_data = _m._call_service(
            "/v1/docs/generate",
            {
                "system_id": manifest.system_id,
                "commit_ref": commit_ref,
                "intended_purpose": manifest.intended_purpose,
                "provider_name": "Unknown Provider",
                "high_risk_presumption": manifest.high_risk_presumption,
                "training_data_description": manifest.training_data_description,
                "model_architecture": manifest.model_architecture,
                "performance_metrics": manifest.performance_metrics,
                "known_limitations": manifest.known_limitations,
                "human_oversight_measures": manifest.human_oversight_measures,
                "monitoring_approach": manifest.monitoring_approach,
                "incident_response_procedure": manifest.incident_response_procedure,
                **oversight_payload(manifest),
                **agent_inventory_payload(manifest),
            },
        )
        if status >= 400:
            dossier_ok = False
        else:
            bundle_cs = doc_data.get("bundle_checksum", "")
            if bundle_cs:
                evidence_hashes.append(bundle_cs)
    except Exception:
        dossier_ok = False

    duration_ms = int((time.monotonic() - start_ms) * 1000)

    # Determine final result
    if not dossier_ok and pending_verifications_count > 0:
        result = ScanResult.DEGRADED_COMPLETE
    elif failed_controls:
        result = ScanResult.CONTROL_FAIL
    else:
        result = ScanResult.PASS

    artifact = _finalize_artifact(
        install_id,
        manifest.system_id,
        commit_ref,
        scan_mode,
        result,
        failed_controls,
        evidence_hashes,
        rationale_hash,
        pending_verifications_count,
        duration_ms,
        eval_summary=eval_summary,
        scan_summary=scan_summary,
    )

    # Steps 9 — emit completion events
    _m._emit_event(
        "compliance_check_completed",
        {
            "install_id": install_id,
            "system_id": manifest.system_id,
            "status": result.value,
            "duration_ms": duration_ms,
            "failed_controls": failed_controls,
            "pending_verifications_count": pending_verifications_count,
        },
    )
    _m._emit_event(
        "first_scan_completed",
        {
            "install_id": install_id,
            "system_id": manifest.system_id,
            "result": result.value,
            "duration_ms": duration_ms,
        },
    )

    # Step 8 (appending the artifact to the ledger) happens in `check_cmd`,
    # once the artifact is final and signed.
    return artifact, risk_high


def _run_local_check(
    manifest: SystemManifest,
    commit_ref: str,
    scan_mode: str,
    install_id: str,
    eval_summary: EvalSummary | None = None,
    eval_failed: list[str] | None = None,
    eval_hashes: list[str] | None = None,
    scan_summary: ScanSummary | None = None,
    change_context: str | None = None,
) -> tuple[ScanStatusArtifact, bool]:
    """Local engine fallback — no services required.

    Returns `(artifact, risk_high)` — see `_run_service_check` for why
    `risk_high` travels alongside the artifact rather than being read back
    off `artifact.result` (HALT-WIRE / E-12(a)).
    """
    start_ms = time.monotonic()

    assessment_input = AssessmentInput(
        model=ModelMetadata(
            name=manifest.system_id,
            version=commit_ref,
            modality="text",
            use_case=manifest.intended_purpose,
            deployment_context=scan_mode,
        ),
        answers=_answers_from_change_context(change_context),
    )
    risk_result = assess(assessment_input)
    risk_high = risk_result.risk_level == RiskLevel.HIGH
    result, failed_controls = _result_from_local(risk_result)
    if eval_failed:
        failed_controls = list(dict.fromkeys(failed_controls + eval_failed))
        if result == ScanResult.PASS:
            result = ScanResult.CONTROL_FAIL

    import hashlib

    rationale_hash = (
        f"sha256:{hashlib.sha256(risk_result.evidence_summary.encode()).hexdigest()}"
    )
    duration_ms = int((time.monotonic() - start_ms) * 1000)
    evidence_hashes = list(eval_hashes or [])

    return (
        _finalize_artifact(
            install_id,
            manifest.system_id,
            commit_ref,
            scan_mode,
            result,
            failed_controls,
            evidence_hashes,
            rationale_hash,
            0,
            duration_ms,
            eval_summary=eval_summary,
            scan_summary=scan_summary,
        ),
        risk_high,
    )


def _finalize_artifact(
    install_id: str,
    system_id: str,
    commit_ref: str,
    scan_mode: str,
    result: ScanResult,
    failed_controls: list[str],
    evidence_hashes: list[str],
    rationale_hash: str,
    pending_verifications_count: int,
    duration_ms: int,
    eval_summary: EvalSummary | None = None,
    scan_summary: ScanSummary | None = None,
) -> ScanStatusArtifact:
    """Build the unsigned ScanStatusArtifact (`check_cmd` signs it last)."""
    return ScanStatusArtifact(
        install_id=install_id,
        system_id=system_id,
        commit_ref=commit_ref,
        result=result,
        failed_controls=failed_controls,
        evidence_hashes=evidence_hashes,
        rationale_hash=rationale_hash,
        duration_ms=duration_ms,
        pending_verifications_count=pending_verifications_count,
        signature=None,
        eval_summary=eval_summary,
        scan_summary=scan_summary,
    )


def _sign_artifact(
    artifact: ScanStatusArtifact, sign: bool, *, strict: bool = False
) -> ScanStatusArtifact:
    """Return a signed copy of `artifact` when `sign` is set and a key is available.

    The signature covers every other field, so this must run only once the
    artifact is final (stamped included) — anything changed afterwards no longer
    verifies. A key that is present but unusable is a hard error (exit 2) when
    `strict` (explicit --sign), else a warning.
    """
    from opencomplai_cli import main as _m
    from opencomplai_cli.check_signing import signing_key_available

    if not (sign and signing_key_available(_m._SIGNING_KEY)):
        return artifact
    try:
        from opencomplai_core.signing import sign_artifact

        signature = sign_artifact(artifact, _m._SIGNING_KEY)
    except Exception as exc:
        if strict:
            _m.err_console.print(
                f"[red]Error:[/red] signing failed: {escape(str(exc))}"
            )
            sys.exit(2)
        _m.err_console.print(
            f"[yellow]Warning: signing failed: {escape(str(exc))}[/yellow]"
        )
        return artifact
    return artifact.model_copy(update={"signature": signature})


def _print_artifact_human(
    artifact: ScanStatusArtifact,
    written_to: str = "compliance-artifact.json",
    today: date | None = None,
    eval_report: EvalReport | None = None,
) -> None:
    from opencomplai_cli import main as _m
    from opencomplai_cli.commands.evals import print_not_measured

    result_color = "green" if artifact.result == ScanResult.PASS else "red"
    _m.console.print("\n[bold]Opencomplai Compliance Check[/bold]")
    _m.console.print(f"  system_id:    {artifact.system_id}")
    _m.console.print(f"  commit_ref:   {artifact.commit_ref}")
    _m.console.print(
        f"  result:       [bold {result_color}]{artifact.result.value.upper()}[/bold {result_color}]"
    )
    _m.console.print(f"  duration_ms:  {artifact.duration_ms}")
    _m.console.print(
        f"  signed:       {'yes' if artifact.signature else 'no (OSS unsigned)'}"
    )
    if artifact.failed_controls:
        _m.console.print(f"  failed_controls: {', '.join(artifact.failed_controls)}")
    if artifact.pending_verifications_count:
        _m.console.print(
            f"  pending_verifications: {artifact.pending_verifications_count}"
        )
    if artifact.eval_summary:
        _m.console.print(
            f"  eval_outcome:      {artifact.eval_summary.overall_outcome.value}"
        )
        print_not_measured(artifact.eval_summary, eval_report)
    if artifact.scan_summary:
        _m.console.print(f"  scan_severity:     {artifact.scan_summary.severity.value}")
        if artifact.scan_summary.discrepancies:
            _m.console.print(
                f"  scan_gaps:         {', '.join(artifact.scan_summary.discrepancies)}"
            )
    if artifact.gap_report is not None:
        lines = timeline_lines(
            (row.article for row in artifact.gap_report.articles), today or today_utc()
        )
        if lines:
            _m.console.print("\n  [bold]Regulatory timeline[/bold]")
            for line in lines:
                _m.console.print(f"    {escape(line)}")
    _m.console.print(f"\n  [dim]Artifact written to {written_to}[/dim]")


def _load_oversight_evidence(manifest, oversight_log, agent_log):
    from opencomplai_cli.commands.oversight_log import load_evidence

    return load_evidence(manifest, oversight_log, agent_log)


def _uk_agent_log(manifest, targets: list[str], agent_log: Path | None):
    """The decision log UK_AGENTIC reads, verified once (D-21): an explicit
    --agent-log, or the default agent-log.jsonl when it exists. None when the
    pack is not a target or no log file exists; UKA-08 is then NOT EVALUATED
    with the reason "no agent decision log supplied" (or N/A when no tool is
    approval-gated). A log whose chain fails is returned as is: UKA-02 FAILs
    with log_chain_broken and UKA-08 is NOT EVALUATED with the reason
    "decision log chain broken; see UKA-02"."""
    if "UK_AGENTIC" not in targets:
        return None
    from opencomplai_core.uk_agentic import load_agent_log

    from opencomplai_cli.summaries_emit import _DEFAULT_AGENT_LOG

    path = agent_log or Path(_DEFAULT_AGENT_LOG)
    if not path.is_file():
        return None
    return load_agent_log(path, manifest.agent_inventory)


def _note_uk_agentic(framework_reports, output) -> None:
    """D-10: say so when UK_AGENTIC has nothing in scope (every row N/A)."""
    from opencomplai_core.uk_agentic import NOTHING_IN_SCOPE_NOTE

    from opencomplai_cli import main as _m

    uk = framework_reports.get("UK_AGENTIC")
    if uk is None or uk.report.articles or not uk.report.not_applicable:
        return
    if output == OutputFormat.human:
        _m.console.print(f"[dim]{NOTHING_IN_SCOPE_NOTE}[/dim]")
    else:
        _m.err_console.print(f"[dim]{NOTHING_IN_SCOPE_NOTE}[/dim]")


def _uk_not_evaluated(manifest, today, agent_log) -> dict[str, str]:
    """Reasons of the UK rows left out as Not evaluated (UKA-08: no decision log,
    or a broken chain), for the CLI table only. Fixed strings, no names."""
    from opencomplai_core.uk_agentic import ROW_IDS, evaluate

    try:
        results = evaluate(manifest, today=today, agent_log=agent_log)
    except Exception:  # display only; the report already has the verdicts
        return {}
    return {
        rid: results[rid].not_evaluated
        for rid in (ROW_IDS[7],)
        if results[rid].not_evaluated
    }


def _print_uk_agentic(
    framework_report,
    *,
    gated: bool,
    fail_on: str,
    not_evaluated: dict[str, str] | None = None,
) -> None:
    """One line per UKA check: FAIL / WARN / PASS (declared, not verified) /
    N/A / NOT RUN / NOT EVALUATED / ERROR, with the warning codes (or the
    Not evaluated reason). Text is fixed vocabulary plus codes; tool and model
    names are only in `agents report --profile uk`."""
    from opencomplai_core.frameworks import (
        fail_capable,
        gate_failures,
        requirement_title,
    )
    from opencomplai_core.uk_agentic import ROW_IDS, uk_display_status

    from opencomplai_cli import main as _m

    rows = {r.article: r for r in framework_report.report.articles}
    na = framework_report.report.not_applicable
    failed = (
        set(gate_failures({"UK_AGENTIC": framework_report}, ["UK_AGENTIC"], fail_on))
        if gated
        else set()
    )
    head = "UK_AGENTIC (beta)"
    if gated:
        head += f" gate: {'failed' if failed else 'passed'} (fail_on {fail_on})"
    _m.console.print(f"\n[bold]{escape(head)}[/bold]")
    for rid in ROW_IDS:
        short = rid.partition(":")[2]
        title = requirement_title(rid) or ""
        row = rows.get(rid)
        if row is None:
            label = "N/A" if rid in na else "NOT EVALUATED"
            codes = "" if rid in na else (not_evaluated or {}).get(rid, "")
        else:
            label = uk_display_status(row)
            codes = ", ".join(row.warning_codes or [])
            if row.fail_codes:
                codes = ", ".join([*(row.fail_codes or []), *(row.warning_codes or [])])
        mode = "" if fail_capable(rid) else " [warn-only]"
        line = f"  {short}  {label:<5} {title}{mode}"
        if codes:
            line += f" ({codes})"
        _m.console.print(escape(line), soft_wrap=True, highlight=False)
