"""`opencomplai scan` command and the scan rendering helpers shared with check and init."""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import typer
from opencomplai_core.models import (
    CorroborationReport,
    DiscrepancySeverity,
    EvalReport,
    ScanSummary,
    SystemManifest,
)
from opencomplai_core.output_envelope import wrap_scan_output
from opencomplai_core.project_config import find_project_config
from opencomplai_core.scan_engine import run_scan, scan_summary_from_report
from opencomplai_core.scanner.feature_types import ScanConfig, ScanProgressCallback
from opencomplai_core.scanner.ocignore import ensure_ocignore
from opencomplai_core.scanner.registry import DETECTOR_REGISTRY
from rich.markup import escape
from rich.progress import (
    BarColumn,
    Progress,
    SpinnerColumn,
    TaskID,
    TaskProgressColumn,
    TextColumn,
    TimeElapsedColumn,
)

from opencomplai_cli import __version__, coverage_notice, leads
from opencomplai_cli.commands._types import FailOnLevel, OutputFormat
from opencomplai_cli.commands.snippet import read_display_snippet
from opencomplai_cli.inputs import load_manifest


def _evidence_provenance(detector_version: str | None = None) -> dict:
    """
    Provenance metadata (EVID-PROV) attached to CLI-emitted evidence payloads —
    identifies the CLI as the collecting source and when collection happened.
    """
    provenance = {
        "source": "opencomplai-cli",
        "source_version": __version__,
        "detector_version": detector_version,
        "collected_at": datetime.now(UTC).isoformat(),
    }
    return {k: v for k, v in provenance.items() if v is not None}


def _redacted_report_payload(report: CorroborationReport) -> dict:
    """Ledger-safe corroboration payload — locations and hashes only."""
    return {
        "scan_id": report.scan_id,
        "system_id": report.system_id,
        "commit_ref": report.commit_ref,
        "scanner_version": report.scanner_version,
        "declared_purpose": report.declared_purpose,
        "declared_categories": report.declared_categories,
        "detected_categories": report.detected_categories,
        "discrepancies": report.discrepancies,
        "severity": report.severity.value,
        "report_hash": report.report_hash,
        "locations": sorted({loc for ev in report.evidence for loc in ev.locations}),
        "rationale_codes": sorted({ev.rationale_code for ev in report.evidence}),
        "provenance": _evidence_provenance(detector_version=report.scanner_version),
    }


def _scan_should_fail(
    report: CorroborationReport,
    fail_on: FailOnLevel,
    baseline_categories: list[str] | None,
) -> bool:
    # Incomplete / hostile-repo conditions fail the scan regardless of
    # fail_on level: a detector crash means the scan didn't run correctly,
    # not that its findings were merely below the configured severity gate.
    # Silently passing here is the fail-open behavior a compliance gate must
    # not have — a crashed detector's evidence is simply missing, and a
    # "pass" verdict built on incomplete evidence is worse than no verdict.
    if report.scan_errors or report.detector_errors:
        return True
    # Opt-in policy: the file asked for the check, so a hit fails the scan at
    # any fail_on level (like gate.frameworks failing `check`). Never set by default.
    if report.unapproved_ai_endpoints:
        return True
    if fail_on == FailOnLevel.none:
        return False
    if fail_on == FailOnLevel.critical:
        return report.severity == DiscrepancySeverity.CRITICAL
    if fail_on == FailOnLevel.major:
        return report.severity in (
            DiscrepancySeverity.MAJOR,
            DiscrepancySeverity.CRITICAL,
        )
    if fail_on == FailOnLevel.new_major:
        baseline = set(baseline_categories or [])
        new_gaps = [d for d in report.discrepancies if d not in baseline]
        return bool(new_gaps) and report.severity in (
            DiscrepancySeverity.MAJOR,
            DiscrepancySeverity.CRITICAL,
        )
    return False


class RichScanProgress:
    def __init__(self) -> None:
        self._progress = Progress(
            SpinnerColumn(),
            TimeElapsedColumn(),
            TextColumn("[bold]{task.description}"),
            BarColumn(bar_width=32),
            TaskProgressColumn(),
            TextColumn("[dim]{task.fields[label]}"),
        )
        self._tasks: dict[str, TaskID] = {}
        self._progress.start()

    def on_phase(self, phase: str, total: int) -> None:
        labels = {
            "inventory": "Inventorying files",
            "extract": "Extracting features",
            "detect": "Running detectors",
            "ai_intent": "Annotating callsites",
        }
        desc = labels.get(phase, phase)
        if phase not in self._tasks:
            self._tasks[phase] = self._progress.add_task(
                desc, total=total or None, label=""
            )
        else:
            self._progress.update(self._tasks[phase], total=total or None)

    def on_step(self, phase: str, current: int, label: str = "") -> None:
        if phase in self._tasks:
            self._progress.update(self._tasks[phase], completed=current, label=label)

    def on_done(
        self,
        elapsed_s: float,
        file_count: int,
        skip_reasons: dict[str, int] | None = None,
        limits_hit: list[str] | None = None,
    ) -> None:
        from opencomplai_cli import main as _m

        self._progress.stop()
        reasons = skip_reasons or {}
        ignored = reasons.get("ignored", 0)
        over_limit = reasons.get("oversized", 0)
        skip_part = ""
        if ignored or over_limit:
            skip_part = f" ({ignored} ignored, {over_limit} over limit)"
        line = (
            f"[dim]Completed in {elapsed_s:.1f} s  ·  {file_count} files inventoried"
            f"{skip_part}  ·  6 extractors  ·  {len(DETECTOR_REGISTRY)} detectors"
        )
        if limits_hit:
            unique_limits = sorted({h.split(":")[0] for h in limits_hit})
            line += f"  ·  limits: {', '.join(unique_limits)}"
        line += "[/dim]"
        _m.console.print(line)


def _bootstrap_ocignore(
    repo_root: Path,
    *,
    ocignore_path: Path | None,
    bootstrap: bool,
    quiet: bool = False,
) -> ScanConfig:
    from opencomplai_cli import main as _m

    resolved_root = repo_root.resolve()
    out = _m.err_console if quiet else _m.console  # JSON mode keeps stdout pure
    if bootstrap:
        if not resolved_root.exists():
            out.print(
                "[yellow]Warning:[/yellow] repo-root does not exist — "
                "cannot create .ocignore. Check --repo-root path."
            )
        elif not resolved_root.is_dir():
            out.print(
                "[yellow]Warning:[/yellow] repo-root is not a directory — "
                "cannot create .ocignore."
            )
        else:
            created, path = ensure_ocignore(resolved_root, ocignore_path=ocignore_path)
            if created:
                out.print(
                    f"[dim]Created scan config at {path} (edit patterns and limits as needed)[/dim]"
                )
            elif not path.exists():
                out.print(
                    "[yellow]Warning:[/yellow] could not create .ocignore — "
                    "scanning with empty exclusions and unlimited limits."
                )
    return ScanConfig(ocignore_path=ocignore_path)


def _run_scan_corroboration(
    manifest: SystemManifest,
    commit_ref: str,
    repo_root: Path,
    *,
    emit_evidence: bool = False,
    baseline_categories: list[str] | None = None,
    baseline_ref: str | None = None,
    progress_cb: ScanProgressCallback | None = None,
    scan_config: ScanConfig | None = None,
    ai_intent: bool = False,
    ai_model: str | None = None,
    ai_deep: bool = False,
    ai_legacy: bool = False,
    lead_areas: frozenset[int] = frozenset(),
) -> tuple[ScanSummary, CorroborationReport, list[str]]:
    """Returns (scan_summary, full_report, extra_evidence_hashes)."""
    from opencomplai_cli import main as _m

    report = run_scan(
        system_id=manifest.system_id,
        commit_ref=commit_ref,
        repo_root=repo_root.resolve(),
        declared_purpose=manifest.intended_purpose,
        config=scan_config or ScanConfig(),
        baseline_ref=baseline_ref,
        baseline_categories=baseline_categories,
        progress_cb=progress_cb,
        ai_intent=ai_intent,
        ai_model=ai_model,
        ai_deep=ai_deep,
        ai_legacy=ai_legacy,
        lead_areas=lead_areas,
    )
    # Before the summary, any dump or digest, so the sidecar and its hash agree.
    report.default_scan_coverage = coverage_notice.default_scan_coverage(
        intent_analysis_ran=ai_intent and (ai_legacy or report.eu_ai_scan is not None)
    )
    summary = scan_summary_from_report(report)
    extra_hashes: list[str] = [report.report_hash, *summary.evidence_hashes]
    if emit_evidence:
        evt_id = _m._emit_event("code_corroboration", _redacted_report_payload(report))
        if evt_id:
            extra_hashes.append(evt_id)
    return summary, report, extra_hashes


def _render_scan_md(report: CorroborationReport) -> str:
    lines = [
        f"# Code Corroboration Scan — {report.scan_id}",
        "",
        f"**Timestamp:** {report.generated_at}",
        "",
        "## Summary",
        "",
        "| Field | Value |",
        "|-------|-------|",
        f"| Severity | {report.severity.value} |",
        f"| Declared categories | {', '.join(report.declared_categories) or '(none)'} |",
        f"| Detected categories | {', '.join(report.detected_categories) or '(none)'} |",
        f"| Discrepancy count | {len(report.discrepancies)} |",
        "",
    ]
    if report.discrepancies:
        lines.append("## Discrepancies")
        lines.append("")
        for d in report.discrepancies:
            lines.append(f"- {d}")
        lines.append("")
    lines.extend(
        [
            "## Evidence",
            "",
            "| Location | Token | Category | Confidence | Scope |",
            "|----------|-------|----------|------------|-------|",
        ]
    )
    for ev in report.evidence:
        loc = ev.locations[0] if ev.locations else "(none)"
        lines.append(
            f"| {loc} | {ev.token_label} | {ev.category.value} | "
            f"{ev.confidence:.2f} | {ev.scope.value} |"
        )
    lines.append("")
    return "\n".join(lines)


_INTENT_AREA_LABELS: dict[int | None, str] = {
    None: "unresolved",
    1: "1 Biometrics",
    2: "2 Critical infrastructure",
    3: "3 Education",
    4: "4 Employment",
    5: "5 Essential services",
    6: "6 Law enforcement",
    7: "7 Migration",
    8: "8 Justice & democracy",
}


_INTENT_TIER_ORDER = {
    "prohibited": 0,
    "autonomous_high_risk": 1,
    "advisory_high_risk": 2,
    "high_risk": 3,
    "other": 4,
}


_INTENT_DETAIL_LIMIT = 10


# `scan --propose` backend when --ai-model is absent: the deterministic one.
_PROPOSE_DEFAULT_MODEL = "codebert-onnx"

BUILTIN_MATCHER_NOTICE = (
    "AI intent: using the built-in matcher (codebert-onnx, local and deterministic). "
    "Choose another with --ai-model or `opencomplai ai configure`."
)


def _announce_builtin_matcher() -> None:
    """One stderr line when `--ai-intent` runs on the default matcher.

    Silent when a saved config or the plugin's absence means something else runs.
    """
    from opencomplai_cli import main as _m

    try:
        from opencomplai_ai.config import get_active_model
    except ImportError:
        return
    if get_active_model() == _PROPOSE_DEFAULT_MODEL:
        _m.err_console.print(f"[dim]{BUILTIN_MATCHER_NOTICE}[/dim]", soft_wrap=True)


def _render_eu_ai_scan(report: CorroborationReport, *, verbose: bool = False) -> None:
    """Print EU AI Act workflow output from structured eu_ai_scan summary."""
    from collections import Counter, defaultdict

    from opencomplai_cli import main as _m

    summary = report.eu_ai_scan
    _m.console.print("\n[bold]EU AI Act Scan[/bold]")
    _m.console.print("  " + "─" * 40)

    if summary is None:
        _m.console.print("  [dim]No AI usage sites detected after gating.[/dim]")
        return

    by_type: dict[str, set[str]] = defaultdict(set)
    by_type_tokens: dict[str, set[str]] = defaultdict(set)
    for cap in summary.capabilities:
        by_type[cap.usage_type].add(cap.file)
        by_type_tokens[cap.usage_type].add(cap.function)

    _m.console.print(
        f"\n  [bold]1. AI usage map[/bold] "
        f"({summary.gated_callsite_count} sites in "
        f"{len({c.file for c in summary.capabilities})} files)"
    )
    for usage_type in sorted(by_type.keys()):
        files = by_type[usage_type]
        tokens = ", ".join(sorted(by_type_tokens[usage_type])[:5])
        _m.console.print(f"     {usage_type:18} {len(files):>3} files   {tokens}")

    if verbose and summary.capabilities:
        _m.console.print("\n  [dim]Detailed AI callsites:[/dim]")
        for cap in summary.capabilities[:50]:
            _m.console.print(
                f"     [cyan]{cap.location}[/cyan]  {cap.function}  ({cap.usage_type})"
            )
        if len(summary.capabilities) > 50:
            _m.console.print(
                f"     [dim]... and {len(summary.capabilities) - 50} more[/dim]"
            )

    _m.console.print(
        f"\n  [bold]2. Prohibited (Art. 5)[/bold] — {len(summary.prohibited)} findings"
    )
    for f in summary.prohibited[: 10 if not verbose else None]:
        _m.console.print(f"     [red]{f.location}[/red]  {f.function}")
        if f.eu_obligation:
            _m.console.print(
                f"       [yellow]{' | '.join(f.eu_obligation[:2])}[/yellow]"
            )

    _m.console.print(
        f"\n  [bold]3. High-risk (Annex III)[/bold] — {len(summary.high_risk)} findings"
    )
    area_groups: Counter[int | None] = Counter()
    for f in summary.high_risk:
        area_groups[f.annex_iii_area] += 1
    for area, count in sorted(area_groups.items(), key=lambda x: x[0] or 99):
        label = _INTENT_AREA_LABELS.get(area, "unresolved")
        _m.console.print(f"     {label:28} {count:>3}")
    for f in summary.high_risk[: 10 if not verbose else None]:
        label = _INTENT_AREA_LABELS.get(f.annex_iii_area, "unresolved")
        _m.console.print(
            f"     [cyan]{f.location}[/cyan]  {f.function}  [dim]{label}[/dim]"
        )
        if f.eu_obligation:
            _m.console.print(
                f"       [yellow]{' | '.join(f.eu_obligation[:3])}[/yellow]"
            )

    _m.console.print(
        f"\n  [bold]4. Limited-risk (Art. 50)[/bold] — {len(summary.limited_risk)} findings"
    )
    for f in summary.limited_risk[: 10 if not verbose else None]:
        _m.console.print(f"     [cyan]{f.location}[/cyan]  {f.function}")
        if f.eu_obligation:
            _m.console.print(f"       [yellow]{f.eu_obligation[0]}[/yellow]")

    _m.console.print("\n  [bold]5. Declaration cross-check[/bold]")
    _m.console.print(
        f"     declared:      {', '.join(report.declared_categories) or '(none)'}"
    )
    _m.console.print(
        f"     detected:        {', '.join(report.detected_categories) or '(none)'}"
    )
    if report.discrepancies:
        _m.console.print(f"     discrepancies: {', '.join(report.discrepancies)}")
    else:
        _m.console.print("     discrepancies: (none)")

    all_regulatory = [
        *summary.prohibited,
        *summary.high_risk,
        *summary.limited_risk,
    ]
    with_rationale = [f for f in all_regulatory if f.rationale is not None]
    _m.console.print(
        f"\n  [bold]6. Flag rationale[/bold] — {len(with_rationale)} flagged lines"
    )
    if not with_rationale:
        _m.console.print("     [dim](no regulatory-tier findings to explain)[/dim]")
    else:
        display = with_rationale if verbose else with_rationale[:_INTENT_DETAIL_LIMIT]
        for f in display:
            _m.console.print(f"     [cyan]{f.location}[/cyan]  [dim]{f.function}[/dim]")
            if f.rationale:
                _m.console.print(f"       [bold]WHY:[/bold] {f.rationale.summary}")
                action = f.needed_action or (
                    f.rationale.needed_action if f.rationale else None
                )
                if action:
                    _m.console.print(f"       [bold]ACTION:[/bold] {action}")
                if verbose:
                    if f.rationale.matched_signals:
                        _m.console.print(
                            f"       [dim]signals:[/dim] {', '.join(f.rationale.matched_signals)}"
                        )
                    if f.rationale.regulation_ref:
                        _m.console.print(
                            f"       [dim]regulation:[/dim] {f.rationale.regulation_ref}"
                        )
                    if f.rationale.gate_reason:
                        _m.console.print(
                            f"       [dim]gate:[/dim] {f.rationale.gate_reason}"
                        )
        hidden = len(with_rationale) - len(display)
        if hidden > 0:
            _m.console.print(
                f"\n     [dim]... and {hidden} more (use --ai-verbose to show all)[/dim]"
            )

    _render_candidates(summary)


def _render_candidates(summary) -> None:
    """List import candidates apart from the findings: leads, never counted."""
    from opencomplai_cli import main as _m

    if not summary.candidates:
        return
    _m.console.print("\n  [bold]Candidates (leads for a person, not findings)[/bold]")
    for c in summary.candidates:
        _m.console.print(
            f"     {escape(c.library)}  {escape(c.file)}:{c.line}  {c.reason}"
            f"  ({leads.LEAD_LABEL})"
        )


def _intent_risk_tier(ann) -> str:
    if getattr(ann, "art5_prohibited", False):
        return "prohibited"
    if ann.decision_autonomy == "autonomous" and ann.consequential in (
        "yes",
        "unknown",
    ):
        return "autonomous_high_risk"
    if (
        ann.decision_autonomy in ("advisory", "human_in_loop")
        and ann.annex_iii_area is not None
    ):
        return "advisory_high_risk"
    if ann.annex_iii_area is not None:
        return "high_risk"
    return "other"


def _intent_sort_key(ev) -> tuple:
    ann = ev.intent_annotation
    tier = _intent_risk_tier(ann)
    area = ann.annex_iii_area if ann.annex_iii_area is not None else 99
    return (_INTENT_TIER_ORDER.get(tier, 5), area, -(ann.confidence or 0.0))


def _render_intent_analysis(intent_items: list, *, verbose: bool = False) -> None:
    """Print grouped Annex III summary and ranked intent detail rows."""
    from collections import Counter

    from opencomplai_cli import main as _m

    _m.console.print("\n[bold]AI Intent Analysis[/bold]")
    _m.console.print("  " + "─" * 40)

    groups: Counter[tuple[str, str]] = Counter()
    for ev in intent_items:
        ann = ev.intent_annotation
        area_label = _INTENT_AREA_LABELS.get(ann.annex_iii_area, "unresolved")
        tier = _intent_risk_tier(ann)
        groups[(area_label, tier)] += 1

    _m.console.print("  [bold]Summary by Annex III area / risk tier[/bold]")
    summary_rows = sorted(
        groups.items(),
        key=lambda item: (
            _INTENT_TIER_ORDER.get(item[0][1], 5),
            item[0][0],
        ),
    )
    for (area_label, tier), count in summary_rows:
        _m.console.print(f"    {area_label:28} {tier:22} {count:>3}")

    sorted_items = sorted(intent_items, key=_intent_sort_key)
    display_items = sorted_items if verbose else sorted_items[:_INTENT_DETAIL_LIMIT]
    hidden = len(sorted_items) - len(display_items)

    _m.console.print("\n  [bold]Callsite details[/bold]")
    for ev in display_items:
        ann = ev.intent_annotation
        loc = ev.locations[0] if ev.locations else ""
        area_label = _INTENT_AREA_LABELS.get(ann.annex_iii_area, "unresolved")
        tier = _intent_risk_tier(ann)
        _m.console.print(
            f"  [cyan]{loc}[/cyan]  [dim]{ev.token_label}[/dim]  "
            f"[dim]area:[/dim] {area_label}  [dim]tier:[/dim] {tier}"
        )
        _m.console.print(f"    decision_autonomy : {ann.decision_autonomy}")
        _m.console.print(f"    subject_type      : {ann.subject_type}")
        _m.console.print(f"    consequential     : {ann.consequential}")
        if ann.eu_obligation:
            obligation_str = " | ".join(ann.eu_obligation[:3])
            _m.console.print(
                f"    eu_obligation     : [yellow]{obligation_str}[/yellow]"
            )
        if ann.explanation:
            _m.console.print(
                f"    explanation       : [italic dim]{ann.explanation}[/italic dim]"
            )
        if ann.needed_action:
            _m.console.print(
                f"    needed_action     : [green]{ann.needed_action}[/green]"
            )
        _m.console.print(f"    confidence        : {ann.confidence:.2f}")

    if hidden > 0:
        _m.console.print(
            f"\n  [dim]... and {hidden} more (use --ai-verbose to show all)[/dim]"
        )


def _print_scan_human(
    report: CorroborationReport,
    *,
    ai_intent: bool = False,
    ai_verbose: bool = False,
    ai_legacy: bool = False,
    repo_root: Path | None = None,
) -> None:
    from opencomplai_cli import main as _m

    _m.console.print("\n[bold]Code Corroboration Scan[/bold]")
    _m.console.print(f"  severity:     {report.severity.value}")
    _m.console.print(
        f"  declared:     {', '.join(report.declared_categories) or '(none)'}"
    )
    _m.console.print(
        f"  detected:     {', '.join(report.detected_categories) or '(none)'}"
    )
    if report.discrepancies:
        _m.console.print(f"  discrepancies: {', '.join(report.discrepancies)}")
    else:
        _m.console.print("  discrepancies: (none)")

    empty_inventory = next(
        (w for w in report.warnings if w.startswith("empty_inventory:")),
        None,
    )
    if empty_inventory:
        _m.console.print(
            f"\n  [yellow]Warning:[/yellow] {empty_inventory.split(':', 1)[1].strip()}"
        )

    if not ai_intent or ai_legacy:
        if report.evidence:
            _m.console.print("  evidence:")
            for ev in report.evidence[:8]:
                for loc in ev.locations[:3]:
                    _m.console.print(
                        f"    - {loc}  "
                        f'[dim]token:[/dim] "{ev.token_label}"  '
                        f"[dim]category:[/dim] {ev.category.value}  "
                        f"[dim]confidence:[/dim] {ev.confidence:.2f}"
                    )
                    snippet = read_display_snippet(loc, repo_root)
                    if snippet:
                        _m.console.print(f"      [italic dim]{snippet}[/italic dim]")
        else:
            _m.console.print(
                "  [dim]No local AI signals detected — not a compliance verdict.[/dim]"
            )

    if ai_intent:
        if ai_legacy:
            intent_items = [
                ev for ev in report.evidence if ev.intent_annotation is not None
            ]
            if intent_items:
                _render_intent_analysis(intent_items, verbose=ai_verbose)
            else:
                _m.console.print(
                    "\n[dim]AI Intent Analysis: no callsites annotated (plugin ran but found no signals).[/dim]"
                )
        else:
            _render_eu_ai_scan(report, verbose=ai_verbose)
    else:
        leads.render_leads(_m.console, report, _INTENT_AREA_LABELS)

    if report.unapproved_ai_endpoints:
        _m.console.print("\n[bold]Unapproved AI endpoints[/bold] (scan fails)")
        for row in report.unapproved_ai_endpoints:
            _m.console.print(
                f"  - {row.location}  {row.provider} ({row.kind}: {row.detail})",
                soft_wrap=True,
                markup=False,
                highlight=False,
            )
        _m.console.print(
            "  Heuristic: approve a provider in opencomplai.yaml "
            "scan.ai_endpoint_policy.approved_providers, or confirm a "
            "self-hosted server and declare models[].hosting: self_hosted.",
            soft_wrap=True,
            markup=False,
            highlight=False,
        )

    for line in coverage_notice.notice_lines(report):
        _m.console.print(line, soft_wrap=True)

    _m.console.print(
        "\n  [dim]Declaration is authoritative; confirm or update intended_purpose.[/dim]"
    )


def scan_cmd(
    manifest_file: Path = typer.Option(
        Path("system-manifest.json"), "--manifest", "-m"
    ),
    repo_root: Path = typer.Option(Path("."), "--repo-root"),
    commit_ref: str = typer.Option("HEAD", "--commit-ref"),
    emit_evidence: bool = typer.Option(True, "--emit-evidence/--no-emit-evidence"),
    enqueue_review: bool = typer.Option(False, "--enqueue-review/--no-enqueue-review"),
    baseline: Path | None = typer.Option(
        None, "--baseline", help="JSON file with accepted discrepancy categories"
    ),
    fail_on: FailOnLevel = typer.Option(
        FailOnLevel.none,
        "--fail-on",
        help=(
            "Gate on discrepancy severity (default: none — no severity-based "
            "gating). A detector or scan error always fails regardless of this "
            "setting; the scan didn't run correctly, so its evidence can't be "
            "used to justify a pass."
        ),
    ),
    output: OutputFormat = typer.Option(OutputFormat.human, "--output", "-o"),
    output_file: Path | None = typer.Option(
        None, "--output-file", "-f", help="Write scan results to file (.json or .md)"
    ),
    sarif_output: Path | None = typer.Option(
        None,
        "--sarif-output",
        help="Write scan evidence as SARIF 2.1.0 (for GitHub code scanning / GHAS upload)",
    ),
    ocignore_path: Path | None = typer.Option(
        None, "--ocignore", help="Path to .ocignore (must be inside --repo-root)"
    ),
    ocignore_bootstrap: bool = typer.Option(
        True,
        "--ocignore-bootstrap/--no-ocignore-bootstrap",
        help="Create default .ocignore on first scan if missing",
    ),
    strict: bool = typer.Option(
        False,
        "--strict",
        help="Exit 2 on unknown keys in the manifest instead of warning",
    ),
    ai_intent: bool = typer.Option(
        False,
        "--ai-intent",
        help=(
            "Enable AI intent classification (requires opencomplai-ai; "
            "default model codebert-onnx, the deterministic matcher)"
        ),
    ),
    ai_model: str | None = typer.Option(
        None,
        "--ai-model",
        help=(
            "AI model to use (default codebert-onnx; overrides "
            "~/.opencomplai/ai-config.yaml)"
        ),
    ),
    ai_deep: bool = typer.Option(
        False,
        "--ai-deep",
        help=(
            "Run AI intent analysis on every callsite in the repo. "
            "By default only callsites from files with lexical findings are annotated (faster)."
        ),
    ),
    ai_verbose: bool = typer.Option(
        False,
        "--ai-verbose",
        help="Show all AI intent callsite annotations (default: top 10 by risk tier).",
    ),
    ai_legacy: bool = typer.Option(
        False,
        "--ai-legacy",
        help=(
            "Restore pre-v2 behavior: ungated lexical evidence and Art.50 default "
            "for non-regulatory callsites."
        ),
    ),
    framework_detectors: bool = typer.Option(
        False,
        "--framework-detectors",
        help=(
            "Opt-in: AST-level framework-object detection (LangChain AgentExecutor, "
            "CrewAI Crew, AutoGen ConversableAgent, LangGraph StateGraph, etc.) — "
            "informational only, in addition to the existing lexical orchestration signal."
        ),
    ),
    quick: bool = typer.Option(
        False,
        "--quick",
        help=(
            "Zero-config discovery scan: skip manifest loading, never gate CI, never "
            "emit ledger events. Prints detected categories and a suggested `init` command."
        ),
    ),
    propose: bool = typer.Option(
        False,
        "--propose",
        help=(
            "Write classification-proposal.json: a suggested classification from "
            "your code that `opencomplai accept --proposal` can confirm"
        ),
    ),
) -> None:
    """Cross-check declared purpose against AI capability signals in the repo."""
    from opencomplai_cli import main as _m

    model_flag_given = ai_model is not None
    if propose:
        if quick or ai_legacy:
            _m.err_console.print(
                "[red]Error:[/red] --propose needs a manifest and the default "
                "intent analysis (not --quick or --ai-legacy)."
            )
            sys.exit(2)
        _m._require_ai_plugin()
        if ai_model is None:  # deterministic by default; ignores ai-config.yaml
            ai_model = _PROPOSE_DEFAULT_MODEL
        ai_intent = True  # the proposal is built from the intent findings
    if quick:
        fail_on = FailOnLevel.none
        emit_evidence = False
        enqueue_review = False
        manifest = SystemManifest(
            system_id="quick-scan",
            intended_purpose="",
            compliance_target="EU_AI_ACT",
            high_risk_presumption=False,
            commit_ref=commit_ref,
        )
    elif not manifest_file.exists():
        _m.err_console.print(f"[red]Error:[/red] manifest not found: {manifest_file}")
        sys.exit(2)
    else:
        manifest = load_manifest(manifest_file, strict)
    baseline_categories: list[str] | None = None
    baseline_ref: str | None = None
    if baseline is not None:
        if not baseline.exists():
            _m.err_console.print(f"[red]Error:[/red] baseline not found: {baseline}")
            sys.exit(2)
        baseline_data = json.loads(baseline.read_text(encoding="utf-8"))
        baseline_categories = baseline_data.get("accepted_categories", [])
        baseline_ref = baseline_data.get("baseline_ref")

    intent_requested = ai_intent
    if ai_intent:
        ai_intent = _m._preload_ai_model(ai_model)
    if ai_intent and not model_flag_given:
        _announce_builtin_matcher()
    # After the preload, so a failed preload does not suppress the leads.
    area_leads = leads.lead_areas(ai_intent, ai_legacy, propose)
    # The hint follows the flags as passed: a skipped intent analysis is not a leads request.
    if (
        leads.want_leads(intent_requested, ai_legacy, propose)
        and not leads.plugin_installed()
    ):
        _m.err_console.print(f"[dim]{leads.INSTALL_HINT}[/dim]", soft_wrap=True)

    requested_repo_root = repo_root
    try:
        from opencomplai_core.scan_engine import validate_scan_repo_root

        repo_root = validate_scan_repo_root(repo_root, auto_correct=True)
    except FileNotFoundError as exc:
        _m.err_console.print(f"[red]Error:[/red] {exc}")
        _m.err_console.print(
            "[dim]Tip: use the website project's own system-manifest.json when scanning "
            "a different repo.[/dim]"
        )
        sys.exit(2)
    except NotADirectoryError as exc:
        _m.err_console.print(f"[red]Error:[/red] {exc}")
        sys.exit(2)

    if not requested_repo_root.exists() and repo_root.exists():
        _m.err_console.print(
            f"[yellow]Note:[/yellow] auto-corrected --repo-root "
            f"{requested_repo_root} → {repo_root}"
        )
        website_manifest = repo_root / "system-manifest.json"
        if (
            manifest_file.resolve() != website_manifest.resolve()
            and website_manifest.is_file()
        ):
            _m.err_console.print(
                f"[dim]Tip: consider --manifest {website_manifest} for this repo.[/dim]"
            )

    progress_cb: ScanProgressCallback | None = None
    if output == OutputFormat.human and sys.stdout.isatty():
        progress_cb = RichScanProgress()

    scan_config = _bootstrap_ocignore(
        repo_root,
        ocignore_path=ocignore_path,
        bootstrap=ocignore_bootstrap,
        quiet=(output == OutputFormat.json),
    )

    project_config_path = find_project_config(repo_root)
    resolved_fail_on = fail_on
    resolved_framework_detectors = framework_detectors
    if project_config_path is not None:
        project_config = _m._project_config(repo_root)
        # Config values only apply where the CLI flag is still at its built-in default —
        # an explicit CLI flag always wins over opencomplai.yaml (never the reverse).
        if fail_on == FailOnLevel.none and project_config.scan_fail_on is not None:
            resolved_fail_on = FailOnLevel(project_config.scan_fail_on)
        if (
            framework_detectors is False
            and project_config.scan_framework_detectors is not None
        ):
            resolved_framework_detectors = project_config.scan_framework_detectors
        (_m.err_console if output == OutputFormat.json else _m.console).print(
            f"[dim]Loaded project config: {project_config_path}[/dim]"
        )
    fail_on = resolved_fail_on
    framework_detectors = resolved_framework_detectors

    scan_config.framework_detectors = framework_detectors
    if (
        project_config_path is not None
        and project_config.approved_ai_providers is not None
    ):
        scan_config.approved_ai_providers = frozenset(
            p.casefold() for p in project_config.approved_ai_providers
        )
        inventory = manifest.agent_inventory
        scan_config.self_hosted_ai_providers = frozenset(
            m.provider.casefold()
            for a in (inventory.agents if inventory else [])
            for m in a.models
            if m.hosting == "self_hosted"
        )

    _summary, report, _ = _m._run_scan_corroboration(
        manifest,
        commit_ref,
        repo_root,
        emit_evidence=emit_evidence,
        baseline_categories=baseline_categories,
        baseline_ref=baseline_ref,
        progress_cb=progress_cb,
        scan_config=scan_config,
        ai_intent=ai_intent,
        ai_model=ai_model,
        ai_deep=ai_deep,
        ai_legacy=ai_legacy,
        lead_areas=area_leads,
    )

    if propose and report.eu_ai_scan is None:
        # "none" would otherwise read as "analysed, nothing found".
        _m.err_console.print(
            "[red]Error:[/red] --propose needs the intent analysis, which did "
            "not run (model not loaded, plugin missing or analysis failed); "
            "no proposal written."
        )
        sys.exit(2)

    if output == OutputFormat.json:
        envelope = wrap_scan_output(
            json.loads(report.model_dump_json()),
            scan_errors=list(report.scan_errors) + list(report.detector_errors),
            tool_version=__version__,
        )
        _m.console.print_json(envelope.model_dump_json(indent=2))
    else:
        _print_scan_human(
            report,
            ai_intent=ai_intent,
            ai_verbose=ai_verbose,
            ai_legacy=ai_legacy,
            repo_root=repo_root,
        )

    if quick:
        categories = ", ".join(report.detected_categories) or "(none)"
        _m.console.print(
            "\n[bold]Discovery only — not a compliance verdict.[/bold] "
            "No manifest was loaded and no CI gate was evaluated.\n"
        )
        _m.console.print(f"[dim]Detected categories:[/dim] {categories}")
        if report.detected_categories:
            purpose_guess = ", ".join(report.detected_categories)
            _m.console.print(
                "\n[bold]Suggested next step:[/bold]\n"
                f'  opencomplai init --system-id <your-system-id> --intended-purpose "{purpose_guess}"\n'
            )
        else:
            _m.console.print(
                "\n[dim]No AI signals detected in this repo — "
                "`opencomplai init` when you have a system to declare.[/dim]\n"
            )
        sys.exit(0)

    if output_file is not None:
        suffix = output_file.suffix.lower()
        if suffix == ".json":
            output_file.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        elif suffix == ".md":
            output_file.write_text(_render_scan_md(report), encoding="utf-8")
        else:
            _m.console.print(
                f"[yellow]Unknown file extension '{suffix}'; writing JSON.[/yellow]"
            )
            output_file.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        _m.console.print(f"[dim]Results written to {output_file}[/dim]")

    if sarif_output is not None:
        from opencomplai_core.scanner.sarif import report_to_sarif

        sarif_output.write_text(
            json.dumps(report_to_sarif(report), indent=2), encoding="utf-8"
        )
        _m.console.print(f"[dim]SARIF written to {sarif_output}[/dim]")

    from opencomplai_cli.provenance import record_written_files

    record_written_files(repo_root, output_file, sarif_output)

    if propose:
        from opencomplai_ai.models import MODEL_CATALOG

        from opencomplai_cli.commands.proposal import write_scan_proposal

        spec = MODEL_CATALOG.get(ai_model)
        backend = spec.runtime if spec is not None else "unknown"
        printer = _m.err_console if output == OutputFormat.json else _m.console
        written = write_scan_proposal(
            report, manifest, repo_root, ai_backend=backend, ai_model_id=ai_model
        )
        printer.print(f"Proposal written: {written}", soft_wrap=True, markup=False)
        printer.print(
            f"Intent backend: {ai_model} ({backend})", soft_wrap=True, markup=False
        )

    if enqueue_review and report.severity in (
        DiscrepancySeverity.MAJOR,
        DiscrepancySeverity.CRITICAL,
    ):
        try:
            _m._call_service(
                "/v1/reviews/enqueue",
                {
                    "system_id": manifest.system_id,
                    "commit_ref": commit_ref,
                    "reason": "manifest_discrepancy",
                    "payload_ref": report.report_hash,
                    "context": {
                        "discrepancies": report.discrepancies,
                        "severity": report.severity.value,
                        "locations": sorted(
                            {loc for ev in report.evidence for loc in ev.locations}
                        )[:20],
                    },
                },
            )
        except Exception:
            pass

    if _scan_should_fail(report, fail_on, baseline_categories):
        sys.exit(1)
    sys.exit(0)


def _write_sidecar_reports(
    scan_report: CorroborationReport | None,
    eval_report: EvalReport | None,
    *,
    quiet: bool = False,
    output_dir: Path = Path("."),
) -> None:
    """
    Write full scan-report.json / eval-report.json sidecars beside
    compliance-artifact.json (D10) so `opencomplai docs generate` can load
    the most recent scan/eval evidence from disk. Only writes what actually
    ran — absence of either report is never fabricated.
    """
    from opencomplai_cli import main as _m

    if scan_report is not None:
        path = output_dir / "scan-report.json"
        path.write_text(scan_report.model_dump_json(indent=2), encoding="utf-8")
        if not quiet:
            _m.console.print(f"[dim]Artifact written to {path}[/dim]")
    if eval_report is not None:
        path = output_dir / "eval-report.json"
        path.write_text(eval_report.model_dump_json(indent=2), encoding="utf-8")
        if not quiet:
            _m.console.print(f"[dim]Artifact written to {path}[/dim]")
