"""`opencomplai gaps` command and the gap-report helpers shared with check, recommend and docs."""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import typer
from opencomplai_core.agent_report import plain_text
from opencomplai_core.backlog import SortOrder, build_backlog, sort_rows
from opencomplai_core.control_catalog import get_catalog
from opencomplai_core.custom_pack import load_custom_pack, register_custom_pack
from opencomplai_core.engine import assess
from opencomplai_core.eval_engine import run_evals, validate_eval_sample_set
from opencomplai_core.framework_suggestions import suggestions
from opencomplai_core.frameworks import (
    CUSTOM_FRAMEWORK_PREFIX,
    EU_AI_ACT,
    FRAMEWORKS,
    eu_in_scope,
    evaluate_targets,
    gate_added_targets,
    requirement_title,
    resolve_targets,
    validate_gate,
)
from opencomplai_core.gap_report import NO_CHECK_RAN, no_session_hint
from opencomplai_core.models import (
    DISCLAIMER_V1,
    DISCLAIMER_V2,
    AssessmentInput,
    Attestation,
    CorroborationReport,
    EvalSampleSet,
    FrameworkReport,
    GapReport,
    GapStatus,
    ModelMetadata,
    NistRmfReport,
    PrincipleSummary,
    SystemManifest,
)
from opencomplai_core.nist_rmf_report import build_nist_rmf_report
from opencomplai_core.output_envelope import wrap_scan_output
from opencomplai_core.principle_report import build_principle_summary
from opencomplai_core.project_config import (
    ProjectConfig,
    find_project_config,
    load_project_config,
)
from opencomplai_core.regulatory_timeline import timeline_lines
from opencomplai_core.status_display import MET_ATTESTED_LABEL, is_met_attested
from rich.markup import escape
from rich.table import Table

from opencomplai_cli import __version__
from opencomplai_cli.attestations import BundleStatus, load_for_run
from opencomplai_cli.commands._types import OutputFormat
from opencomplai_cli.inputs import load_manifest, read_json_file
from opencomplai_cli.mapped_view import (
    add_mapped_columns,
    mapped_cells,
    mapped_payload,
    parse_map_to,
)


def _load_sample_set(
    path: Path | None, manifest: SystemManifest
) -> EvalSampleSet | None:
    from opencomplai_cli import main as _m

    if path is None:
        return None
    if not path.exists():
        _m.err_console.print(f"[red]Error:[/red] sample set not found: {path}")
        sys.exit(2)
    text = path.read_text(encoding="utf-8-sig").strip()
    if not text:
        _m.err_console.print(
            f"[red]Error:[/red] sample set file is empty: {path}\n"
            "  Make sure the file contains a valid EvalSampleSet JSON object."
        )
        sys.exit(2)
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as e:
        _m.err_console.print(
            f"[red]Error:[/red] sample set is not valid JSON: {e}\n  File: {path}"
        )
        sys.exit(2)
    try:
        sample = EvalSampleSet.model_validate(raw)
        validate_eval_sample_set(sample)
    except Exception as e:
        _m.err_console.print(f"[red]Sample set validation error:[/red] {e}")
        sys.exit(2)
    if sample.system_id != manifest.system_id:
        _m.err_console.print(
            f"[red]Error:[/red] sample set system_id '{sample.system_id}' "
            f"must match manifest system_id '{manifest.system_id}'"
        )
        sys.exit(2)
    for ignored in sample.ignored_inputs:
        _m.err_console.print(
            f"[yellow]Warning:[/yellow] sample set: ignored {escape(ignored)}",
            soft_wrap=True,
        )
    return _with_declared_floor(sample, manifest)


def _with_declared_floor(
    sample: EvalSampleSet, manifest: SystemManifest
) -> EvalSampleSet:
    """Fill `threshold_overrides.validity_declared` from the manifest's
    `performance_metrics` accuracy, when the set has labels to measure it on.

    Accuracy below it is a warning and never fails the run; only a `validity_min` in
    the sample set can, and then that floor is the one used. A value outside 0 to 1
    (a percentage, say) is not a floor the evaluator can read and is left alone."""
    floor = next(
        (
            value
            for name, value in manifest.performance_metrics.items()
            if name.strip().casefold() == "accuracy"
        ),
        None,
    )
    if (
        floor is None
        or not 0.0 < floor <= 1.0
        or not {"validity_min", "validity_declared"}.isdisjoint(
            sample.threshold_overrides
        )
        or not sample.labels
        or sample.task_type != "binary_classification"
    ):
        return sample
    return sample.model_copy(
        update={
            "threshold_overrides": {
                **sample.threshold_overrides,
                "validity_declared": floor,
            }
        }
    )


def _read_gap_report(path: Path) -> tuple[GapReport, dict[str, FrameworkReport]]:
    """Load a `--gap-report` file: a bare GapReport or the envelope that
    `opencomplai gaps --output json` prints (report nested under `payload`).
    Also returns the envelope's `frameworks` block, empty when absent.

    Windows PowerShell 5.1 `>` redirection writes UTF-16LE with a BOM, so a
    UTF-16 BOM selects UTF-16; anything else is read as UTF-8 (BOM optional),
    falling back to the locale encoding: a cmd.exe or Git Bash `>` redirect on
    Windows writes the ANSI code page (cp1252), e.g. an em dash as 0x97.
    """
    raw = read_json_file(path)
    frameworks = raw.get("frameworks", {}) if isinstance(raw, dict) else {}
    return GapReport.model_validate(raw), {
        fw: FrameworkReport.model_validate(value) for fw, value in frameworks.items()
    }


def _read_scan_report(path: Path) -> CorroborationReport:
    """A `--scan-report` file: a bare CorroborationReport or the `scan -o json`
    envelope, in any redirect encoding. A bad file exits 2."""
    from opencomplai_cli import main as _m

    try:
        return CorroborationReport.model_validate(read_json_file(path))
    except ValueError as e:  # includes pydantic.ValidationError
        _m.err_console.print(
            f"[red]Error:[/red] scan report {escape(str(path))}: {escape(str(e))}"
        )
        sys.exit(2)


_GAP_STATUS_STYLE = {
    GapStatus.MET: "[green]MET[/green]",
    GapStatus.PARTIAL: "[yellow]PARTIAL[/yellow]",
    GapStatus.MISSING: "[red]MISSING[/red]",
    GapStatus.UNVERIFIED: "[dim]UNVERIFIED[/dim]",
}


_ATTESTATIONS_FILE_HELP = (
    "Read an attestation bundle from this file and merge it into the manifest's "
    "framework_inputs for this run (offline). `opencomplai attestations pull` "
    "writes one. Replaces opencomplai.yaml's attestations."
)


_ATTESTATIONS_REMOTE_HELP = (
    "Fetch the attestation bundle from the endpoint configured in "
    "OPENCOMPLAI_DASHBOARD_URL (with OPENCOMPLAI_API_KEY, as `push` does) and "
    "merge it into the manifest's framework_inputs for this run. Off by default; "
    "if the fetch fails the run goes on with the manifest alone."
)


_CUSTOM_PACK_HELP = (
    "A custom controls pack (JSON or YAML) to assess as a further framework, "
    "CUSTOM_<key>. Attestation-led: a control is Unverified until attested. "
    "The file is data; no code in it runs. It gates only when listed in --gate "
    "or gate.frameworks."
)


def gaps_cmd(
    manifest_file: Path = typer.Option(
        Path("system-manifest.json"),
        "--manifest",
        "-m",
        help="Path to system manifest JSON file",
    ),
    commit_ref: str = typer.Option("HEAD", "--commit-ref", help="Git commit reference"),
    scan_report_file: Path | None = typer.Option(
        None,
        "--scan-report",
        help="Path to a CorroborationReport JSON file from a prior `opencomplai scan --output json`",
    ),
    sample_set_file: Path | None = typer.Option(
        None,
        "--sample-set",
        help="Path to EvalSampleSet JSON for safety/bias/leakage evaluators",
    ),
    repo_root: Path = typer.Option(
        Path("."),
        "--repo-root",
        help="Repository root for artifact path probes (Arts. 9/13/14/16/24/43)",
    ),
    target: list[str] | None = typer.Option(
        None,
        "--target",
        help=(
            "Framework to assess; repeat for several. Replaces the manifest's "
            "compliance_targets (else its compliance_target). EU_AI_ACT is "
            "evaluated natively; NIST_AI_RMF by re-projecting the EU_AI_ACT "
            "evidence per subcategory, with attestations where that evidence "
            "holds nothing — see docs/src/concepts/nist-ai-rmf.md. "
            "ISO_IEC_42001 is the native ISO/IEC 42001 pack, attestation-led "
            "(unreviewed), not a certification. ISO_IEC_27090 is the native "
            "ISO/IEC 27090 AI security guidance pack, attestation-led "
            "(unreviewed); guidance, not a certification. ISO_IEC_27001, SOC_2, "
            "NIS2, DORA, EBA, EIOPA_AI, GDPR, CRA, ETSI_EN_304_223, ISO_IEC_42005 "
            "and ISO_IEC_23894 are further native packs, attestation-led "
            "(unreviewed): no audit, certification or legal assessment — see "
            "docs/src/frameworks/more-packs.md. UK_AGENTIC (beta) checks the "
            "agent inventory's declared controls against UK agentic AI "
            "expectations: declared, not verified; never Met. OWASP_LLM_TOP10 "
            "(beta) is the OWASP Top 10 for LLM Applications (2025) as "
            "attestation rows corroborated by existing evidence. "
            "OWASP_AGENTIC_TOP10 (beta) does the same for the OWASP Top 10 for "
            "Agentic Applications (2026). "
            "US_COLORADO_ADMT (beta) models Colorado's ADMT Act (SB 26-189). "
            "US_NYC_LL144 (beta) models New York City Local Law 144 on "
            "automated employment decision tools. US_CCPA_ADMT (beta) models "
            "California's CCPA regulations on ADMT and risk assessments. "
            "ISO_27701 (beta) models ISO/IEC 27701:2025 privacy controls. "
            "US_CCPA (beta) models the CCPA as amended by the CPRA, "
            "for businesses processing personal information. "
            "UK_FCA_AI_CONTROLS (beta) is a twelve-domain control library "
            "anchored to FCA Handbook rules."
        ),
    ),
    map_to: list[str] | None = typer.Option(
        None,
        "--map-to",
        help=(
            "Add mapped-only DORA and/or EBA citations per EU AI Act article; "
            "repeat for several. A citation, not a verdict: low confidence, "
            "needs review"
        ),
    ),
    strict: bool = typer.Option(
        False,
        "--strict",
        help="Exit 2 on unknown keys in the manifest instead of warning",
    ),
    attestations_file: Path | None = typer.Option(
        None, "--attestations-file", help=_ATTESTATIONS_FILE_HELP
    ),
    attestations_remote: bool = typer.Option(
        False, "--attestations-remote", help=_ATTESTATIONS_REMOTE_HELP
    ),
    oversight_evidence: bool = typer.Option(
        False,
        "--oversight-evidence",
        help=(
            "Let the Art. 14 agent row read Met when signed human review records "
            "(`agents review`) cover every logged approval-gated action"
        ),
    ),
    agent_log: Path | None = typer.Option(
        None, "--agent-log", help="Agent decision log for --oversight-evidence"
    ),
    custom_pack: Path | None = typer.Option(
        None, "--custom-pack", help=_CUSTOM_PACK_HELP
    ),
    output: OutputFormat = typer.Option(OutputFormat.human, "--output", "-o"),
    sort: SortOrder = typer.Option(
        SortOrder.article,
        "--sort",
        help="Row order: article (default) or priority (deadline, severity, effort)",
    ),
) -> None:
    """
    Print a per-requirement gap report (Met/Partial/Missing/Unverified) for
    every target framework, the EU AI Act by default.

    Purely a projection of already-computed rule/obligation/scan/eval results —
    informational only, never gates CI (see `opencomplai check` for the CI gate).
    `--target NIST_AI_RMF` re-projects the same evidence into a per-subcategory
    NIST AI RMF 1.0 profile — no new scanner or evaluator involved.
    `--target ISO_IEC_42001` reports the native ISO/IEC 42001 pack,
    attestation-led (unreviewed); it certifies nothing.
    `--target ISO_IEC_27090` reports the ISO/IEC 27090 AI security guidance
    pack, attestation-led (unreviewed); it certifies nothing.
    Eleven further packs (ISO_IEC_27001, SOC_2, NIS2, DORA, EBA, EIOPA_AI, GDPR,
    CRA, ETSI_EN_304_223, ISO_IEC_42005, ISO_IEC_23894) work the same way.
    """
    from opencomplai_cli import main as _m

    if not manifest_file.exists():
        _m.err_console.print(
            f"[red]Error:[/red] manifest file not found: {manifest_file}"
        )
        _m.err_console.print("Run [bold]opencomplai init[/bold] first.")
        sys.exit(2)

    try:
        manifest = load_manifest(manifest_file, strict)
    except Exception as e:
        _m.err_console.print(f"[red]Validation error:[/red] {e}")
        sys.exit(2)

    targets = _resolve_targets_or_exit(
        manifest, target, _load_custom_pack_or_exit(custom_pack)
    )
    today = datetime.now(UTC).date()
    manifest, _ = _with_attestations(
        manifest,
        targets,
        file_flag=attestations_file,
        remote_flag=attestations_remote,
        repo_root=repo_root,
        today=today,
    )
    gate_config = _project_config(repo_root)
    _warn_custom_gate_never_fails(
        [fw for fw in gate_config.gate_frameworks if fw in targets],
        gate_config.gate_fail_on or "missing",
    )
    try:
        regimes = parse_map_to(map_to)
    except ValueError as e:
        _m.err_console.print(f"[red]Error:[/red] {escape(str(e))}")
        sys.exit(2)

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
        corroboration_report = _read_scan_report(scan_report_file)

    eval_report = None
    sample_set = _load_sample_set(sample_set_file, manifest)
    if sample_set is not None:
        sample_set = sample_set.model_copy(update={"commit_ref": commit_ref})
        eval_report = run_evals(manifest.system_id, commit_ref, sample_set)

    # Evaluated before anything is written: a bad framework_inputs entry
    # exits 2 without touching the sidecars.
    reports = _evaluate_targets_or_exit(
        manifest,
        targets,
        commit_ref=commit_ref,
        risk_result=risk_result,
        corroboration_report=corroboration_report,
        eval_report=eval_report,
        repo_root=repo_root.resolve(),
        today=today,
        oversight_evidence=(
            _load_oversight_evidence(manifest, agent_log)
            if oversight_evidence
            else None
        ),
    )
    _note_attested_unchecked(reports)

    # D10 sidecars: keep the on-disk scan/eval reports the most recent ones,
    # same contract as `check` — only writes what actually ran here.
    _m._write_sidecar_reports(
        corroboration_report, eval_report, quiet=(output == OutputFormat.json)
    )

    report = reports[EU_AI_ACT].report
    principle_summary = build_principle_summary(report)
    report = report.model_copy(update={"principle_summary": principle_summary})
    reports[EU_AI_ACT] = reports[EU_AI_ACT].model_copy(update={"report": report})

    _m._sync_controls_to_vault(
        report,
        manifest,
        quiet=(output == OutputFormat.json),
        extra=[reports[fw] for fw in targets if fw != EU_AI_ACT],
        include_eu=eu_in_scope(manifest, targets),
    )

    nist_report = (
        build_nist_rmf_report(report, _nist_attested(manifest), today)
        if "NIST_AI_RMF" in targets
        else None
    )
    # Exactly one EU AI Act target keeps today's output.
    legacy = targets == [EU_AI_ACT]

    if output == OutputFormat.json:
        envelope_payload = json.loads(report.model_dump_json())
        if nist_report is not None:
            envelope_payload["nist_rmf_report"] = json.loads(
                nist_report.model_dump_json()
            )
        if not legacy:
            envelope_payload["frameworks"] = {
                fw: json.loads(reports[fw].model_dump_json()) for fw in targets
            }
        extra = {
            fw: found
            for fw in targets
            if fw != EU_AI_ACT and (found := suggestions(fw, manifest, today))
        }
        if extra:
            envelope_payload["suggestions"] = extra
        if regimes:
            envelope_payload["mapped_regimes"] = mapped_payload(regimes)
        if sort is SortOrder.priority:
            envelope_payload["backlog"] = build_backlog(report.articles)
        envelope = wrap_scan_output(
            envelope_payload,
            scan_errors=[],
            tool_version=__version__,
            disclaimer=DISCLAIMER_V1 if legacy else DISCLAIMER_V2,
        )
        _m.console.print_json(envelope.model_dump_json(indent=2))
        return

    config = _project_config(repo_root)
    if targets == ["NIST_AI_RMF"]:
        _print_nist_gaps(
            nist_report, manifest.system_id, _gate_note(config, "NIST_AI_RMF")
        )
        if sort is SortOrder.priority:
            _m.console.print("[dim]The NIST table keeps subcategory order.[/dim]")
        return
    for fw in targets:
        if fw == EU_AI_ACT:
            _print_eu_gaps(
                report, principle_summary, manifest.system_id, sort, regimes or None
            )
            if manifest.checker_session is None:
                _m.console.print(f"[yellow]Note:[/yellow] {no_session_hint()}\n")
        else:
            _print_framework_gaps(reports[fw], _gate_note(config, fw), sort)
            _print_suggestions(fw, manifest, today)
    if sort is SortOrder.priority:
        _m.console.print(
            "[dim]Ordered by deadline, severity, effort. "
            "Effort is a rough engineering estimate.[/dim]"
        )


# Custom packs registered in this process, by resolved path: a run over several
# manifests (`check -m a -m b`) loads the same file once.
_CUSTOM_PACKS_LOADED: dict[Path, str] = {}


def _load_oversight_evidence(manifest: SystemManifest, agent_log: Path | None):
    from opencomplai_cli.commands.oversight_log import load_evidence

    return load_evidence(manifest, None, agent_log)


def _load_custom_pack_or_exit(path: Path | None) -> str | None:
    """Register the custom controls pack at `path` and return its framework key;
    None when no pack is given. A pack that cannot be used exits 2."""
    from opencomplai_cli import main as _m

    if path is None:
        return None
    resolved = path.resolve()
    key = _CUSTOM_PACKS_LOADED.get(resolved)
    if key is not None and key in FRAMEWORKS:
        return key
    try:
        pack = load_custom_pack(path)
        register_custom_pack(pack)
    except ValueError as e:
        _m.err_console.print(f"[red]Error:[/red] custom pack: {escape(str(e))}")
        sys.exit(2)
    _CUSTOM_PACKS_LOADED[resolved] = pack.id
    return pack.id


def _resolve_targets_or_exit(
    manifest: SystemManifest,
    cli_targets: list[str] | None,
    custom_pack_key: str | None = None,
) -> list[str]:
    """The frameworks to assess; a loaded custom pack is always one of them."""
    from opencomplai_cli import main as _m

    try:
        targets = resolve_targets(manifest, cli_targets)
    except ValueError as e:
        # the unknown names come from the manifest or the command line
        _m.err_console.print(f"[red]Error:[/red] {escape(plain_text(str(e)))}")
        sys.exit(2)
    if custom_pack_key is not None and custom_pack_key not in targets:
        targets.append(custom_pack_key)
    return targets


def _project_config(repo_root: Path) -> ProjectConfig:
    """`opencomplai.yaml` under `repo_root`, or the built-in defaults; a
    malformed file exits 2."""
    from opencomplai_cli import main as _m

    path = find_project_config(repo_root)
    if path is None:
        return ProjectConfig()
    try:
        return load_project_config(path)
    except ValueError as e:
        # a YAML error quotes the file
        _m.err_console.print(f"[red]Error:[/red] {escape(plain_text(str(e)))}")
        sys.exit(2)


def _resolve_gate(
    targets: list[str],
    cli_frameworks: list[str] | None,
    cli_fail_on: str | None,
    repo_root: Path,
) -> tuple[list[str], str]:
    """Gated frameworks and fail_on. `--gate`/`--gate-fail-on` replace
    opencomplai.yaml's `gate`; a bad gate exits 2 before anything is written.

    A gated pack whose pack.json sets `gate_adds_target` (UK_AGENTIC) is
    appended to `targets` in place, so the caller assesses it (D-07)."""
    from opencomplai_cli import main as _m

    config = _project_config(repo_root)
    frameworks = list(dict.fromkeys(cli_frameworks or config.gate_frameworks))
    fail_on = cli_fail_on or config.gate_fail_on or "missing"
    targets[:] = gate_added_targets(frameworks, targets)
    try:
        validate_gate(frameworks, fail_on, targets)
    except ValueError as e:
        _m.err_console.print(f"[red]Error:[/red] gate: {escape(plain_text(str(e)))}")
        sys.exit(2)
    _warn_custom_gate_never_fails(frameworks, fail_on)
    _warn_uk_agentic_partial_ceiling(frameworks, fail_on)
    return frameworks, fail_on


def _warn_uk_agentic_partial_ceiling(frameworks: Sequence[str], fail_on: str) -> None:
    """UK_AGENTIC rows read Partial at most (no Met in the beta, D-06): with
    fail_on partial or unverified a fail-capable row fails when it carries a
    warning (WARN); a PASS row (declared, not verified) never fails (T42p)."""
    from opencomplai_cli import main as _m

    if "UK_AGENTIC" in frameworks and fail_on in ("partial", "unverified"):
        _m.err_console.print(
            "[yellow]WARN:[/yellow] UK_AGENTIC rows are Partial at most; "
            f"fail_on '{fail_on}' also fails UKA-02 to UKA-05 rows that carry "
            "a warning. Use fail_on 'missing' for UK_AGENTIC."
        )


def _warn_custom_gate_never_fails(frameworks: Sequence[str], fail_on: str) -> None:
    """Say so when a gated custom pack cannot fail the gate. Its rows are only
    Unverified or Met, so only `fail_on: unverified` can fail on them. `gaps` passes
    a `fail_on` read from the project file that nothing has checked: only the two
    levels that cannot fail are named, so no file text is ever printed."""
    from opencomplai_cli import main as _m

    custom = [fw for fw in frameworks if fw.startswith(CUSTOM_FRAMEWORK_PREFIX)]
    if custom and fail_on in ("missing", "partial"):
        _m.err_console.print(
            f"[yellow]WARN:[/yellow] gated custom pack {escape(', '.join(custom))} "
            f"cannot fail the gate at fail_on '{fail_on}': its rows are "
            "Unverified or Met. Use fail_on 'unverified' to fail on a control "
            "with no current attestation."
        )


def _with_attestations(
    manifest: SystemManifest,
    targets: list[str],
    *,
    file_flag: Path | None,
    remote_flag: bool,
    repo_root: Path,
    today: date,
) -> tuple[SystemManifest, BundleStatus | None]:
    """The manifest to evaluate, with the opted-in attestation bundle merged into a
    copy, and what the artifact records of it. Called once per command, before the
    first evaluation. With no flag and no `attestations` in opencomplai.yaml it makes
    no network call and returns the manifest as it is. A bundle file that cannot be
    used exits 2; an endpoint that cannot be used only warns."""
    from opencomplai_cli import main as _m

    try:
        return load_for_run(
            manifest,
            targets,
            file_flag=file_flag,
            remote_flag=remote_flag,
            config=_project_config(repo_root),
            today=today,
            warn=lambda m: _m.err_console.print(f"[yellow]WARN:[/yellow] {escape(m)}"),
        )
    except ValueError as e:  # includes AttestationError
        _m.err_console.print(f"[red]Error:[/red] attestations: {escape(str(e))}")
        sys.exit(2)


def _warn_attestations_unused(
    file_flag: Path | None, remote_flag: bool, why: str
) -> None:
    """Say so when a bundle flag is given to a run that will not read a bundle,
    rather than dropping it (and never validating the file) in silence."""
    from opencomplai_cli import main as _m

    if file_flag is not None or remote_flag:
        _m.err_console.print(
            "[yellow]WARN:[/yellow] --attestations-file/--attestations-remote "
            f"ignored: {escape(why)}"
        )


def _nist_attested(manifest: SystemManifest) -> dict[str, Attestation] | None:
    """The manifest's NIST AI RMF attestations, validated by evaluate_targets."""
    inputs = manifest.framework_inputs.get("NIST_AI_RMF")
    return inputs.attested if inputs else None


def _evaluate_targets_or_exit(
    manifest: SystemManifest, targets: list[str], **kwargs: Any
) -> dict[str, FrameworkReport]:
    from opencomplai_cli import main as _m

    try:
        return evaluate_targets(manifest, targets, **kwargs)
    except ValueError as e:
        _m.err_console.print(f"[red]Error:[/red] {e}")
        sys.exit(2)


def attested_unchecked_count(reports: dict[str, FrameworkReport]) -> int:
    """Rows read Unverified because they are attested but no corroborating check ran."""
    return sum(
        1
        for fr in reports.values()
        for row in fr.report.articles
        if row.status is GapStatus.UNVERIFIED and row.rationale.startswith(NO_CHECK_RAN)
    )


def _note_attested_unchecked(reports: dict[str, FrameworkReport]) -> None:
    """Say why attested rows read Unverified, and the fix. On stderr, so JSON stays clean."""
    from opencomplai_cli import main as _m

    n = attested_unchecked_count(reports)
    if n:
        _m.err_console.print(
            f"[dim]{n} attested row(s) read Unverified because no corroborating check "
            "ran. Run `opencomplai check --scan --with-gaps` from the repository root "
            "(or pass --repo-root) so the checks can run.[/dim]",
            soft_wrap=True,
        )


def _gate_note(config: ProjectConfig, framework: str) -> str | None:
    """How `check` gates `framework` per opencomplai.yaml; None when it does not."""
    if framework not in config.gate_frameworks:
        return None
    rows = {
        "partial": "Missing or Partial",
        "unverified": "Missing, Partial or unattested",
    }.get(config.gate_fail_on or "", "Missing")
    return (
        f"gated in CI: `opencomplai check` fails on its {rows} rows "
        "(opencomplai.yaml gate)"
    )


def _print_nist_gaps(
    nist_report: NistRmfReport, system_id: str, gate_note: str | None = None
) -> None:
    from opencomplai_cli import main as _m

    _m.console.print(
        f"\n[bold]Opencomplai NIST AI RMF Gap Report[/bold] — {system_id}\n"
    )
    _m.console.print(
        "[dim]Re-projected from EU AI Act evidence via each subcategory's mapping "
        "(data/nist_ai_rmf_subcategories.json), or attested where that evidence "
        "is silent — heuristic estimates, not a legal "
        "determination. See docs/src/concepts/nist-ai-rmf.md for the "
        "methodology; no new scanner or evaluator backs this.[/dim]\n"
    )
    rmf_table = Table(show_header=True, header_style="bold")
    rmf_table.add_column("Subcategory", style="dim")
    rmf_table.add_column("Status", min_width=10)
    rmf_table.add_column("Mapping conf.", style="dim")
    rmf_table.add_column("From (EU AI Act)", style="dim")
    rmf_table.add_column("Rationale")
    for row in nist_report.subcategories:
        rmf_table.add_row(
            row.subcategory,
            _GAP_STATUS_STYLE[row.status],
            row.mapping_confidence or "—",
            ", ".join(row.source_eu_ai_act_articles) or "—",
            row.rationale,
        )
    _m.console.print(rmf_table)
    ci = gate_note or "informational only — it does not gate CI"
    _m.console.print(
        f"\n[dim]NIST AI RMF report is {ci}. Every row cites the EU AI Act "
        "evidence it was derived from; UNVERIFIED rows have no "
        "framework_crosswalk.json coverage yet.[/dim]\n"
    )


def _print_eu_gaps(
    report: GapReport,
    principle_summary: PrincipleSummary,
    system_id: str,
    sort: SortOrder = SortOrder.article,
    regimes: list[str] | None = None,
) -> None:
    from opencomplai_cli import main as _m

    _m.console.print(f"\n[bold]Opencomplai Gap Report[/bold] — {system_id}\n")
    _m.console.print(
        "[dim]Statuses are heuristic estimates — not a legal determination.[/dim]\n"
    )
    table = Table(show_header=True, header_style="bold")
    table.add_column("Article", style="dim")
    table.add_column("Mapped", style="dim")
    table.add_column("Status", min_width=10)
    table.add_column("Source", style="dim")
    table.add_column("Evidence", style="dim")
    table.add_column("Rationale")
    if regimes:
        add_mapped_columns(table, regimes)
    catalog = get_catalog()
    for row in sort_rows(report.articles, sort):
        catalog_entry = catalog.get(row.article)
        mapped = catalog_entry.iso_42001_clause if catalog_entry else None
        table.add_row(
            row.article,
            mapped or "—",
            _GAP_STATUS_STYLE[row.status],
            row.source.value,
            row.evidence_ref,
            row.rationale,
            *(mapped_cells(row.article, regimes) if regimes else ()),
        )
    _m.console.print(table)
    _m.console.print(
        "[dim]Mapped: ISO/IEC 42001:2023 clause from the framework crosswalk "
        "(data/framework_crosswalk.json) — a citation, not a computed "
        "conformity verdict.[/dim]\n"
    )
    if regimes:
        _m.console.print(
            "[dim]Mapped only: a citation, not a verdict; needs review.[/dim]\n"
        )
    _print_timeline(report)

    _m.console.print("\n[bold]Principle Summary[/bold]\n")
    principle_table = Table(show_header=True, header_style="bold")
    principle_table.add_column("Principle", style="dim")
    principle_table.add_column("Status", min_width=10)
    principle_table.add_column("Articles", style="dim")
    for p in principle_summary.principles:
        principle_table.add_row(
            p.title, _GAP_STATUS_STYLE[p.status], ", ".join(p.articles)
        )
    _m.console.print(principle_table)

    _m.console.print(
        "\n[dim]Gap report is informational only — it does not gate CI. "
        "See `opencomplai check` for the compliance-artifact.json CI contract.[/dim]\n"
    )


def _print_timeline(report: GapReport, today: date | None = None) -> None:
    """`Regulatory timeline` block for a gap report's articles; dates only
    unless `today` is given."""
    from opencomplai_cli import main as _m

    lines = timeline_lines((row.article for row in report.articles), today)
    if lines:
        _m.console.print("[bold]Regulatory timeline[/bold]")
        for line in lines:
            _m.console.print(f"  {escape(line)}")
        _m.console.print()


def _print_suggestions(fw: str, manifest: SystemManifest, today: date) -> None:
    """What the manifest suggests for `fw`: scope answers and prefills. Nothing here
    changes a row; the person confirms each one."""
    from opencomplai_cli import main as _m

    found = suggestions(fw, manifest, today)
    if not found:
        return
    _m.console.print("[bold]Suggestions[/bold] [dim](not applied)[/dim]")
    for rows in found.values():
        for row in rows:
            _m.console.print(f"  {escape(row['text'])}")
    _m.console.print()


def _print_framework_gaps(
    framework_report: FrameworkReport,
    gate_note: str | None = None,
    sort: SortOrder = SortOrder.article,
) -> None:
    """One non-EU framework's rows, then its exclusions, gate and disclaimer."""
    from opencomplai_cli import main as _m

    _m.console.print(
        f"\n[bold]{escape(framework_report.label)}[/bold] — "
        f"{escape(framework_report.report.system_id)}\n"
    )
    table = Table(show_header=True, header_style="bold")
    table.add_column("Requirement", style="dim")
    table.add_column("Title")
    table.add_column("Status", min_width=10)
    table.add_column("Source", style="dim")
    table.add_column("Evidence", style="dim")
    table.add_column("Rationale")
    for row in sort_rows(framework_report.report.articles, sort):
        # Attested rows carry the provider's own words: print them, not markup.
        status = (
            f"[green]{MET_ATTESTED_LABEL}[/green]"
            if is_met_attested(framework_report.framework, row)
            else _GAP_STATUS_STYLE[row.status]
        )
        table.add_row(
            escape(row.article),
            escape(requirement_title(row.article) or "—"),
            status,
            row.source.value,
            escape(row.evidence_ref),
            escape(row.rationale),
        )
    _m.console.print(table)
    if framework_report.excluded:
        _m.console.print("\n[bold]Excluded[/bold]")
        for rid, reason in framework_report.excluded.items():
            _m.console.print(f"  {escape(rid)}: {escape(reason)}")
    if gate_note:
        _m.console.print(f"\n[dim]This framework is {gate_note}.[/dim]")
    _m.console.print(f"\n[dim]{DISCLAIMER_V2}[/dim]\n")
