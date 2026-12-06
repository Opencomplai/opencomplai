"""Render a combined scan + eval + manifest + gap-report HTML/PDF document
(opencomplai report).

Read-only rendering of already-local artifacts — no network access, no interaction
with signing/evidence/the egress proxy. Does not replace the Annex IV dossier
(`opencomplai docs generate`) and is not a second CI gate: the exit-code contract
stays exclusively with `opencomplai check`.
"""

from __future__ import annotations

import csv
import html
import io
import json
from pathlib import Path
from typing import Any

from opencomplai_core import __version__ as _core_version
from opencomplai_core.backlog import SortOrder, sort_rows
from opencomplai_core.frameworks import (
    EU_AI_ACT,
    FRAMEWORKS,
    data_version,
    pack_requirements,
    requirement_title,
)
from opencomplai_core.models import (
    DISCLAIMER_V1,
    DISCLAIMER_V2,
    AttestationBundleRef,
    EvalSummary,
    FrameworkReport,
    GapReport,
    RiskResult,
    ScanStatusArtifact,
    ScanSummary,
    SystemManifest,
)
from opencomplai_core.output_envelope import wrap_scan_output
from opencomplai_core.regulatory_timeline import (
    date_text,
    format_entry,
    timeline_for_articles,
    timeline_for_requirements,
)
from opencomplai_core.status_display import status_label

_TEMPLATE_PATH = (
    Path(__file__).resolve().parent / "templates" / "report" / "report.html"
)

_STATUS_CLASS = {
    "met": "status-met",
    "missing": "status-missing",
    "partial": "status-partial",
    "unverified": "status-unverified",
}


def _esc(value: object) -> str:
    return html.escape(str(value))


def _render_rule_results_table(risk_result: RiskResult | None) -> str:
    if risk_result is None:
        return "<p><em>No rule-engine result supplied.</em></p>"
    rows = "\n".join(
        f"<tr><td>{_esc(r.rule_name)}</td>"
        f'<td class="{"status-met" if r.passed else "status-missing"}">'
        f"{'PASS' if r.passed else 'FAIL'}</td>"
        f"<td>{_esc(r.reference)}</td>"
        f"<td>{_esc(r.rationale)}</td></tr>"
        for r in risk_result.rule_results
    )
    return (
        "<table><tr><th>Rule</th><th>Status</th><th>Reference</th><th>Rationale</th></tr>"
        f"{rows}</table>"
    )


def _render_gap_report_table(
    gap_report: GapReport | None, sort: SortOrder = SortOrder.article
) -> str:
    if gap_report is None:
        return "<p><em>No gap report supplied — run <code>opencomplai gaps</code> first.</em></p>"
    rows = "\n".join(
        f"<tr><td>{_esc(row.article)}</td>"
        f'<td class="{_STATUS_CLASS[row.status.value]}">{_esc(row.status.value.upper())}</td>'
        f"<td>{_esc(row.source.value)}</td>"
        f"<td>{_esc(row.evidence_ref)}</td>"
        f"<td>{_esc(row.rationale)}</td></tr>"
        for row in sort_rows(gap_report.articles, sort)
    )
    return (
        '<table id="gap-table"><thead><tr><th>Article</th><th>Status</th><th>Source</th>'
        f"<th>Evidence</th><th>Rationale</th></tr></thead><tbody>{rows}</tbody></table>"
        + (
            "\n<p>Not applicable</p><ul>"
            + "".join(
                f"<li>{_esc(rid)}: {_esc(why)}</li>"
                for rid, why in sorted(gap_report.not_applicable.items())
            )
            + "</ul>"
            if gap_report.not_applicable
            else ""
        )
    )


def _row_data(framework_report: FrameworkReport) -> dict[str, Any]:
    """The pack's requirements map, or {} for a derived or unknown pack."""
    return _pack_data(framework_report.framework)


def _pack_data(framework: str) -> dict[str, Any]:
    pack = FRAMEWORKS.get(framework)
    if pack is None:
        return {}
    try:
        return dict(pack_requirements(pack) or {})
    except (OSError, ValueError):
        return {}


def _sources_text(data: object) -> str:
    """`artifact: risk_register (corroborating)`, sources joined by `; `."""
    sources = data.get("sources") if isinstance(data, dict) else None
    parts = []
    for source in sources if isinstance(sources, list) else []:
        if not isinstance(source, dict):
            continue
        text = f"{source.get('kind', '')}: {source.get('ref', '')}"
        if source.get("role"):
            required = ", required" if source.get("required") is True else ""
            text += f" ({source['role']}{required})"
        parts.append(text)
    return "; ".join(parts)


def render_framework_section(
    framework_report: FrameworkReport, sort: SortOrder = SortOrder.article
) -> str:
    """One non-EU framework's section: heading, applicability, rows with
    evidence class and sources, exclusions, timeline and disclaimer."""
    data = _row_data(framework_report)
    articles = framework_report.report.articles
    cells = []
    for row in sort_rows(articles, sort):
        row_data = data.get(row.article)
        title = _esc(requirement_title(row.article) or "—")
        if isinstance(row_data, dict) and row_data.get("needs_founder_review") is True:
            title += "<br><em>mapping not yet reviewed</em>"
        status = _esc(status_label(framework_report.framework, row))
        if row.status.value == "met" and row.corroborated:
            status += " <em>corroborated</em>"
        cells.append(
            f"<tr><td>{_esc(row.article)}</td>"
            f"<td>{title}</td>"
            f'<td class="{_STATUS_CLASS[row.status.value]}">{status}</td>'
            f"<td>{_esc(row.evidence_class or '')}</td>"
            f"<td>{_esc(row.source.value)}</td>"
            f"<td>{_esc(_sources_text(row_data))}</td>"
            f"<td>{_esc(row.evidence_ref)}</td>"
            f"<td>{_esc(row.rationale)}</td></tr>"
        )
    rows = "\n".join(cells)
    meta = f"Data version {_esc(framework_report.data_version)}"
    if framework_report.derived_from:
        meta += f" &middot; derived from {_esc(framework_report.derived_from)}"
    applicability = framework_report.applicability
    scope = ""
    if applicability:
        scope = f"<p>Applicability: {_esc(applicability.get('outcome', ''))}"
        if applicability.get("reason"):
            scope += f" &mdash; {_esc(applicability['reason'])}"
        scope += "</p>\n"
    checked = ""
    if any(row.evidence_class for row in articles):
        n = sum(1 for row in articles if row.evidence_class in ("machine", "hybrid"))
        checked = f"<p>{n} of {len(articles)} requirements checked from evidence</p>\n"
    excluded = "".join(
        f"<li>{_esc(rid)}: {_esc(reason)}</li>"
        for rid, reason in framework_report.excluded.items()
    )
    entries = timeline_for_requirements(row.article for row in articles)
    timeline = "".join(f"<li>{_esc(format_entry(e))}</li>" for e in entries)
    return (
        f"\n\n<h2>{_esc(framework_report.label)}</h2>\n"
        f'<p class="meta">{meta}</p>\n'
        f"{scope}{checked}"
        '<table class="gap-table"><thead><tr><th>Requirement</th><th>Title</th><th>Status</th>'
        "<th>Evidence class</th><th>Source</th><th>Sources</th>"
        "<th>Evidence</th><th>Rationale</th></tr></thead>"
        f"<tbody>{rows}</tbody></table>\n"
        + (f"<p>Excluded</p><ul>{excluded}</ul>\n" if excluded else "")
        + (f"<p>Timeline</p><ul>{timeline}</ul>\n" if timeline else "")
        + f'<p class="meta">{_esc(DISCLAIMER_V2)}</p>'
    )


def _render_timeline_section(gap_report: GapReport | None) -> str:
    """Dates for the gap rows' articles. Absolute dates only: no status words,
    so the report stays reproducible."""
    if gap_report is None:
        return ""
    rows_articles = {row.article for row in gap_report.articles}
    entries = timeline_for_articles(rows_articles)
    if not entries:
        return ""
    rows = "\n".join(
        f"<tr><td>{_esc(date_text(e))}</td>"
        f"<td>{_esc(e.title)}"
        + (f"<br><em>{_esc(e.note)}</em>" if e.note else "")
        + "</td>"
        f"<td>{_esc(', '.join(a for a in e.articles if a in rows_articles))}</td>"
        f"<td>{_esc(e.source)}</td>"
        f"<td>{_esc(e.confidence)}</td></tr>"
        for e in entries
    )
    return (
        "\n\n<h2>Regulatory timeline</h2>\n"
        '<table class="timeline-table"><thead><tr><th>Date</th><th>Obligation</th>'
        "<th>Applies to</th><th>Source</th><th>Confidence</th></tr></thead>"
        f"<tbody>{rows}</tbody></table>\n"
        '<p class="meta">These dates are pending founder review and are not legal advice.</p>'
    )


def _render_eval_summary_block(eval_summary: EvalSummary | None) -> str:
    if eval_summary is None:
        return "<p><em>No eval summary supplied — run with <code>--sample-set</code>.</em></p>"
    failed = ", ".join(eval_summary.failed_evaluator_ids) or "none"
    skipped = ", ".join(eval_summary.skipped_evaluators) or "none"
    return (
        "<table>"
        f"<tr><th>Overall outcome</th><td>{_esc(eval_summary.overall_outcome.value)}</td></tr>"
        f"<tr><th>Eval set</th><td>{_esc(eval_summary.eval_set_id)} "
        f"v{_esc(eval_summary.eval_set_version)}</td></tr>"
        f"<tr><th>Failed evaluators</th><td>{_esc(failed)}</td></tr>"
        f"<tr><th>Skipped evaluators</th><td>{_esc(skipped)}</td></tr>"
        "</table>"
    )


def _render_scan_summary_block(scan_summary: ScanSummary | None) -> str:
    if scan_summary is None:
        return (
            "<p><em>No scan summary supplied — run with <code>--scan</code>.</em></p>"
        )
    categories = ", ".join(scan_summary.detected_categories) or "none"
    discrepancies = ", ".join(scan_summary.discrepancies) or "none"
    return (
        "<table>"
        f"<tr><th>Severity</th><td>{_esc(scan_summary.severity.value)}</td></tr>"
        f"<tr><th>Detected categories</th><td>{_esc(categories)}</td></tr>"
        f"<tr><th>Discrepancies</th><td>{_esc(discrepancies)}</td></tr>"
        "</table>"
    )


def _framework_versions(
    gap_report: GapReport | None,
    framework_reports: dict[str, FrameworkReport] | None,
) -> dict[str, str]:
    """Framework key -> the short hash of the pack data the verdicts came from."""
    versions = {fw: fr.data_version for fw, fr in (framework_reports or {}).items()}
    if gap_report is not None and EU_AI_ACT not in versions:
        try:
            versions[EU_AI_ACT] = data_version(FRAMEWORKS[EU_AI_ACT])
        except (KeyError, OSError, ValueError):
            pass
    return versions


def _render_provenance_block(
    manifest: SystemManifest,
    artifact: ScanStatusArtifact | None,
    gap_report: GapReport | None,
    manifest_sha256: str | None,
    versions: dict[str, str],
) -> str:
    """Who, what, when and with which versions: the lines an auditor cites."""
    bundle = artifact.attestation_bundle if artifact else None
    rows: list[tuple[str, str | None]] = [
        ("System", manifest.system_id),
        ("Commit", manifest.commit_ref),
        (
            "Scan date",
            (artifact.timestamp if artifact else None)
            or (gap_report.generated_at if gap_report else None),
        ),
        ("Report engine version", _core_version),
        ("Scan produced by CLI version", artifact.cli_version if artifact else None),
        ("Rule set version", artifact.rule_set_version if artifact else None),
        ("Manifest SHA-256 (this file)", manifest_sha256),
        (
            "Manifest SHA-256 (at scan)",
            artifact.manifest_sha256 if artifact else None,
        ),
        ("Tree SHA-256 (at scan)", artifact.tree_sha256 if artifact else None),
        (
            "Compliance artifact",
            None
            if artifact is None
            else "signed"
            if artifact.signature
            else "not signed",
        ),
        (
            "Attestation bundle",
            f"{bundle.count} records, SHA-256 {bundle.sha256}, issued "
            f"{bundle.issued_at}, key {bundle.key_id}"
            if isinstance(bundle, AttestationBundleRef)
            else None,
        ),
        (
            "Framework data versions",
            "; ".join(f"{fw} {v}" for fw, v in versions.items()) or None,
        ),
    ]
    body = "\n".join(
        f"  <tr><td>{_esc(label)}</td><td>{_esc(value) if value else 'not recorded'}"
        "</td></tr>"
        for label, value in rows
    )
    return f"<table>\n  <tr><th>Field</th><th>Value</th></tr>\n{body}\n</table>"


def _render_waivers_section(
    manifest: SystemManifest,
    framework_reports: dict[str, FrameworkReport] | None,
    artifact: ScanStatusArtifact | None,
) -> str:
    """Exclusions (waivers) and attestations, as recorded; nothing is inferred."""
    excluded: dict[tuple[str, str], str] = {}
    for fw, fr in (framework_reports or {}).items():
        excluded.update({(fw, rid): why for rid, why in fr.excluded.items()})
    attested: list[tuple[str, str, Any]] = []
    for fw, inputs in manifest.framework_inputs.items():
        excluded.update({(fw, rid): why for rid, why in inputs.excluded.items()})
        attested.extend((fw, rid, att) for rid, att in inputs.attested.items())

    out = ["\n<h2>Waivers and attestations</h2>"]
    if excluded:
        rows = "\n".join(
            f"<tr><td>{_esc(fw)}</td><td>{_esc(rid)}</td><td>{_esc(why)}</td></tr>"
            for (fw, rid), why in sorted(excluded.items())
        )
        out.append(
            "<p>Exclusions (waivers) declared in the manifest. An exclusion records "
            "a reason only, not an author or a date: use the version history of the "
            "manifest for those.</p>\n"
            "<table><thead><tr><th>Framework</th><th>Requirement</th>"
            f"<th>Reason</th></tr></thead><tbody>{rows}</tbody></table>"
        )
    if attested:
        rows = "\n".join(
            f"<tr><td>{_esc(fw)}</td><td>{_esc(rid)}</td><td>{_esc(att.statement)}</td>"
            f"<td>{_esc(att.attested_by)}</td><td>{_esc(att.attested_at)}</td>"
            f"<td>{_esc(att.valid_until or 'no expiry')}</td>"
            "<td>"
            + _esc(
                "; ".join(
                    f"{e.kind}: {e.ref}" + (f" (sha256 {e.sha256})" if e.sha256 else "")
                    for e in att.evidence
                )
            )
            + "</td></tr>"
            for fw, rid, att in sorted(attested, key=lambda a: (a[0], a[1]))
        )
        out.append(
            "<p>Attestations are statements by the people named; they are recorded, "
            "not verified.</p>\n"
            "<table><thead><tr><th>Framework</th><th>Requirement</th><th>Statement</th>"
            "<th>Attested by</th><th>Attested at</th><th>Valid until</th>"
            f"<th>Evidence pointers</th></tr></thead><tbody>{rows}</tbody></table>"
        )
    bundle = artifact.attestation_bundle if artifact else None
    if isinstance(bundle, AttestationBundleRef):
        out.append(
            f"<p>{bundle.count} further records came from the attestation bundle "
            f"listed above; their effect is in the status rows, and the records are "
            "not repeated here.</p>"
        )
    if not excluded and not attested:
        out.append("<p><em>None recorded in the manifest.</em></p>")
    return "\n".join(out) + "\n"


_CSV_COLUMNS = (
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
)


def _csv_cell(value: object) -> str:
    """Neutralise a leading formula character so a spreadsheet shows text."""
    text = str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def _render_csv(
    gap_report: GapReport | None,
    framework_reports: dict[str, FrameworkReport] | None,
    sort: SortOrder,
    versions: dict[str, str],
) -> str:
    """One row per requirement across the EU AI Act and every other framework,
    plus one row per not-applicable or excluded requirement. CRLF, no timestamp."""
    reports: list[tuple[str, GapReport]] = []
    if gap_report is not None:
        reports.append((EU_AI_ACT, gap_report))
    reports += [
        (fw, fr.report)
        for fw, fr in (framework_reports or {}).items()
        if fw != EU_AI_ACT
    ]
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(_CSV_COLUMNS)
    for fw, report in reports:
        data = _pack_data(fw)
        version = versions.get(fw, "")
        for row in sort_rows(report.articles, sort):
            writer.writerow(
                _csv_cell(cell)
                for cell in (
                    fw,
                    row.article,
                    requirement_title(row.article) or "",
                    row.status.value,
                    row.evidence_class or "",
                    row.source.value,
                    row.evidence_ref,
                    row.rationale,
                    _sources_text(data.get(row.article)),
                    version,
                )
            )
        seen = {row.article for row in report.articles}
        excluded = (framework_reports or {}).get(fw)
        skipped = [
            ("not_applicable", rid, why) for rid, why in report.not_applicable.items()
        ]
        skipped += [
            ("excluded", rid, why)
            for rid, why in (excluded.excluded if excluded else {}).items()
        ]
        for status, rid, why in sorted(skipped, key=lambda s: (s[1], s[0])):
            if rid not in seen:
                writer.writerow(
                    _csv_cell(cell)
                    for cell in (
                        fw,
                        rid,
                        requirement_title(rid) or "",
                        status,
                        "",
                        "",
                        "",
                        why,
                        "",
                        version,
                    )
                )
    return out.getvalue()


def render_report(
    manifest: SystemManifest,
    *,
    artifact: ScanStatusArtifact | None = None,
    gap_report: GapReport | None = None,
    risk_result: RiskResult | None = None,
    eval_summary: EvalSummary | None = None,
    scan_summary: ScanSummary | None = None,
    framework_reports: dict[str, FrameworkReport] | None = None,
    fmt: str = "html",
    sort: SortOrder = SortOrder.article,
    manifest_sha256: str | None = None,
) -> bytes | str:
    """Render a combined report. `fmt` is "html", "pdf" or "csv".

    "csv" is one row per requirement for a spreadsheet; `manifest_sha256` (the
    manifest file's digest, LF-normalised) is shown in the HTML provenance table.

    `gap_report`/`eval_summary`/`scan_summary`/`framework_reports` default to
    whatever is embedded on `artifact` when not passed explicitly, so a single
    `compliance-artifact.json` (optionally produced with `check --with-gaps
    --scan`) is sufficient input.

    `framework_reports` (a multi-framework run's reports) adds one section per
    framework other than the EU AI Act, whose rows are the gap report table,
    and is embedded in the JSON envelope. Without it the output is unchanged.
    """
    if artifact is not None:
        gap_report = gap_report or artifact.gap_report
        eval_summary = eval_summary or artifact.eval_summary
        scan_summary = scan_summary or artifact.scan_summary
        framework_reports = framework_reports or artifact.framework_reports

    versions = _framework_versions(gap_report, framework_reports)
    if fmt == "csv":
        return _render_csv(gap_report, framework_reports, sort, versions)

    template = _TEMPLATE_PATH.read_text(encoding="utf-8")

    envelope_payload = {
        "system_id": manifest.system_id,
        "commit_ref": manifest.commit_ref,
        "gap_report": json.loads(gap_report.model_dump_json()) if gap_report else None,
        "eval_summary": json.loads(eval_summary.model_dump_json())
        if eval_summary
        else None,
        "scan_summary": json.loads(scan_summary.model_dump_json())
        if scan_summary
        else None,
    }
    sections = [
        framework_report
        for framework, framework_report in (framework_reports or {}).items()
        if framework != EU_AI_ACT
    ]
    if framework_reports:
        envelope_payload["framework_reports"] = {
            framework: json.loads(framework_report.model_dump_json())
            for framework, framework_report in framework_reports.items()
        }
    envelope = wrap_scan_output(
        envelope_payload,
        tool_version=_core_version,
        disclaimer=DISCLAIMER_V2 if framework_reports else DISCLAIMER_V1,
    )
    envelope_json = html.escape(envelope.model_dump_json(), quote=False)

    replacements = {
        "{{system_id}}": _esc(manifest.system_id),
        "{{commit_ref}}": _esc(manifest.commit_ref),
        "{{generated_at}}": _esc(gap_report.generated_at if gap_report else "n/a"),
        "{{intended_purpose}}": _esc(manifest.intended_purpose),
        "{{compliance_target}}": _esc(manifest.compliance_target),
        "{{high_risk_presumption}}": _esc(manifest.high_risk_presumption),
        "{{provenance_block}}": _render_provenance_block(
            manifest, artifact, gap_report, manifest_sha256, versions
        ),
        "{{waivers_section}}": _render_waivers_section(
            manifest, framework_reports, artifact
        ),
        "{{rule_results_table}}": _render_rule_results_table(risk_result),
        "{{gap_report_table}}": _render_gap_report_table(gap_report, sort),
        "{{framework_reports_section}}": "".join(
            render_framework_section(framework_report, sort)
            for framework_report in sections
        ),
        "{{regulatory_timeline_section}}": _render_timeline_section(gap_report),
        "{{eval_summary_block}}": _render_eval_summary_block(eval_summary),
        "{{scan_summary_block}}": _render_scan_summary_block(scan_summary),
        "{{envelope_json}}": envelope_json,
    }
    html_doc = template
    for placeholder, value in replacements.items():
        html_doc = html_doc.replace(placeholder, value)

    if fmt == "html":
        return html_doc

    if fmt == "pdf":
        try:
            from fpdf import FPDF
        except ImportError as exc:
            msg = "PDF export requires the optional 'reports' dependency (fpdf2>=2.7)"
            raise ImportError(msg) from exc

        pdf = FPDF()
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()
        pdf.set_font("Helvetica", size=11)

        def write_line(text: str) -> None:
            safe = text.encode("latin-1", errors="replace").decode("latin-1")
            pdf.multi_cell(0, 6, safe)
            pdf.ln(2)

        write_line(f"Opencomplai Compliance Report - {manifest.system_id}")
        write_line(f"Commit: {manifest.commit_ref}")
        write_line(f"Intended purpose: {manifest.intended_purpose}")
        if gap_report is not None:
            write_line("Gap report:")
            for row in sort_rows(gap_report.articles, sort):
                write_line(
                    f"{row.article}: {row.status.value.upper()} "
                    f"({row.source.value}: {row.evidence_ref})"
                )
        if gap_report is not None:
            lines = [
                format_entry(e)
                for e in timeline_for_articles(r.article for r in gap_report.articles)
            ]
            if lines:
                write_line("Regulatory timeline:")
                for line in lines:
                    write_line(line)
        for framework_report in sections:
            write_line(f"{framework_report.label}:")
            for row in sort_rows(framework_report.report.articles, sort):
                write_line(
                    f"{row.article}: {status_label(framework_report.framework, row)} "
                    f"({row.source.value}: {row.evidence_ref})"
                )
        return bytes(pdf.output())

    msg = f"Unsupported report format: {fmt!r} (expected 'html', 'pdf' or 'csv')"
    raise ValueError(msg)
