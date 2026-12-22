"""Build a per-article Met/Partial/Missing/Unverified gap report (opencomplai gaps).

This module performs no new analysis — it is a pure, deterministic projection of
already-computed rule (`RiskResult`), obligation (`compliance_checker` catalog),
scan (`CorroborationReport`), and evaluator (`EvalReport`) outputs onto the EU AI
Act article taxonomy, plus thin artifact path probes. The Article -> source mapping
lives in `data/gap_article_map.json`.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import UTC, date, datetime
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

from opencomplai_core.agent_sources import AGENT_SOURCE_REF, agent_gap_status
from opencomplai_core.compliance_checker.catalog import load_obligations
from opencomplai_core.context_checks import RunInputs
from opencomplai_core.exemption_gap import exemption_record_status
from opencomplai_core.gap_probes import (
    STUB_SOURCE_REFS,
    artifact_gap_status,
    corroboration_status,
    supporting_gap_status,
)
from opencomplai_core.manifest_sources import manifest_gap_status
from opencomplai_core.models import (
    SEED_EVAL_SET_ID,
    ArticleGapSource,
    ArticleGapStatus,
    Attestation,
    ConfidenceLabel,
    CorroborationReport,
    EvalReport,
    EvaluatorResult,
    GapReport,
    GapStatus,
    RiskResult,
)
from opencomplai_core.oversight_evidence import OversightCoverage
from opencomplai_core.uk_agentic import (
    UK_AGENTIC_SOURCE_REF,
    AgentLogInput,
    NotApplicable,
    NotEvaluated,
    uk_row_status,
)

if TYPE_CHECKING:
    from opencomplai_core.models import CheckerSessionRef, SystemManifest

_DATA_DIR = Path(__file__).resolve().parent / "data"

# How bad each status is: MISSING > PARTIAL > UNVERIFIED > MET. When an article
# draws on several sources the worst one wins, so a stricter source can never be
# masked by a laxer one that merely happened to be evaluated first. UNVERIFIED
# outranks MET because an article is only as evidenced as its least-evidenced
# source: an unverified obligation alongside a passing rule means work remains,
# and reporting MET would understate that.
#
# `principle_report` rolls these same rows up and must rank them identically, so
# it imports this table rather than keeping its own copy.
STATUS_SEVERITY: dict[GapStatus, int] = {
    GapStatus.MET: 0,
    GapStatus.UNVERIFIED: 1,
    GapStatus.PARTIAL: 2,
    GapStatus.MISSING: 3,
}

# Scan signals whose presence is a detection, never a compliance verdict: they can
# never read MET on their own, even inside a declared Annex III area.
SCAN_NO_VERDICT: frozenset[str] = frozenset(
    {"agent_framework", "mcp_server", "pii_dataflow"}
)


@lru_cache(maxsize=1)
def load_gap_article_map() -> dict[str, Any]:
    path = _DATA_DIR / "gap_article_map.json"
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def _with_honesty(
    row: ArticleGapStatus,
    *,
    confidence: float | None,
    label: ConfidenceLabel,
) -> ArticleGapStatus:
    return row.model_copy(
        update={
            "confidence": confidence,
            "confidence_label": label,
            "disclaimer_ref": "DISCLAIMER_V1",
        }
    )


def _rule_status(rule_id: str, risk_result: RiskResult) -> ArticleGapStatus | None:
    for rule in risk_result.rule_results:
        if rule.rule_id == rule_id:
            return _with_honesty(
                ArticleGapStatus(
                    article="",
                    status=GapStatus.MET if rule.passed else GapStatus.MISSING,
                    source=ArticleGapSource.RULE,
                    evidence_ref=rule.rule_id,
                    rationale=rule.rationale,
                ),
                confidence=0.9,
                label=ConfidenceLabel.MEASURED,
            )
    return None


def _obligation_status(obligation_id: str) -> ArticleGapStatus | None:
    obligations = load_obligations()
    obligation = obligations.get(obligation_id)
    if obligation is None:
        return None
    return _with_honesty(
        ArticleGapStatus(
            article="",
            status=GapStatus.UNVERIFIED,
            source=ArticleGapSource.OBLIGATION,
            evidence_ref=obligation_id,
            rationale=f"Obligation '{obligation.title}' applies; no automated verification run.",
        ),
        confidence=None,
        label=ConfidenceLabel.NOT_ASSESSED,
    )


def _scan_status(
    signal_category: str, corroboration_report: CorroborationReport
) -> ArticleGapStatus | None:
    matched = [
        finding
        for finding in corroboration_report.findings
        if finding.signal_category.value == signal_category
    ]
    if not matched:
        return None

    # `discrepancies` holds Annex III taxonomy keys (e.g. "employment"), not
    # signal categories, so a finding is discrepant when one of the areas it
    # maps to is undeclared.
    discrepancies = set(corroboration_report.discrepancies)
    discrepant = [
        finding for finding in matched if discrepancies & set(finding.mapped_taxonomy)
    ]
    if discrepant:
        areas = sorted(
            discrepancies.intersection(
                t for finding in discrepant for t in finding.mapped_taxonomy
            )
        )
        return _with_honesty(
            ArticleGapStatus(
                article="",
                status=GapStatus.MISSING,
                source=ArticleGapSource.SCAN,
                evidence_ref=discrepant[0].finding_id,
                rationale=(
                    f"Scan detected '{signal_category}' evidence mapping to "
                    f"{', '.join(areas)}, not reflected in the declared manifest "
                    f"purpose ({len(discrepant)} finding(s))."
                ),
            ),
            confidence=0.6,
            label=ConfidenceLabel.HEURISTIC_ESTIMATE,
        )
    declared = set(corroboration_report.declared_categories)
    in_declared_area = signal_category not in SCAN_NO_VERDICT and any(
        finding.mapped_taxonomy and set(finding.mapped_taxonomy) <= declared
        for finding in matched
    )
    if not in_declared_area:
        return _with_honesty(
            ArticleGapStatus(
                article="",
                status=GapStatus.UNVERIFIED,
                source=ArticleGapSource.SCAN,
                evidence_ref=matched[0].finding_id,
                rationale=(
                    f"{len(matched)} scan finding(s) for signal category "
                    f"'{signal_category}' detected, no compliance verdict."
                ),
            ),
            confidence=None,
            label=ConfidenceLabel.NOT_ASSESSED,
        )
    return _with_honesty(
        ArticleGapStatus(
            article="",
            status=GapStatus.MET,
            source=ArticleGapSource.SCAN,
            evidence_ref=matched[0].finding_id,
            rationale=(
                f"{len(matched)} scan finding(s) for signal category '{signal_category}', "
                "consistent with declaration."
            ),
        ),
        confidence=0.65,
        label=ConfidenceLabel.HEURISTIC_ESTIMATE,
    )


def _evaluator_result(
    evaluator_id: str, eval_report: EvalReport
) -> EvaluatorResult | None:
    return next(
        (r for r in eval_report.results if r.evaluator_id == evaluator_id), None
    )


def _evaluator_status(
    evaluator_id: str, eval_report: EvalReport
) -> ArticleGapStatus | None:
    """The row of one evaluator: Met only when every metric was measured.

    A pass that does not count reads Unverified, because it read Met in older versions
    and a gate can fail on Partial. Under the id of the seed corpus it never read Met,
    so there it stays Partial, unless nobody asked for the evaluator.
    """
    result = _evaluator_result(evaluator_id, eval_report)
    if result is None or (result.skip_reason or "").endswith("_not_supplied"):
        # The second is an optional input nobody gave (only the evaluators in
        # measurements.py say so): the row reads as if it had not run.
        return None
    outcome = result.outcome.value
    rationale = f"{evaluator_id} ({result.reference}): {outcome}."
    if result.not_measured:
        rationale += f" Not measured: {result.not_measured}."
    if outcome == "pass" and result.measured:
        status = GapStatus.MET
    elif (
        outcome == "pass"
        and eval_report.eval_set_id == SEED_EVAL_SET_ID
        and not result.advisory
    ):
        status = GapStatus.PARTIAL
    elif outcome in ("pass", "skipped") or result.on_bundled_probe:
        status = GapStatus.UNVERIFIED
    elif result.advisory:
        status = GapStatus.UNVERIFIED
        rationale += (
            f" {'; '.join(result.findings)}. A warning only: the sample set asks for no "
            "such limit."
        )
    else:
        status = GapStatus.MISSING if outcome == "fail" else GapStatus.PARTIAL
    unsure = status is GapStatus.UNVERIFIED
    return _with_honesty(
        ArticleGapStatus(
            article="",
            status=status,
            source=ArticleGapSource.EVALUATOR,
            evidence_ref=result.evidence_hash,
            rationale=rationale,
        ),
        confidence=result.score if result.measured and not unsure else None,
        label=ConfidenceLabel.NOT_ASSESSED if unsure else ConfidenceLabel.MEASURED,
    )


def attestation_evidence_ref(attestation: Attestation) -> str:
    """The `evidence_ref` of a row decided by `attestation`.

    A record id (set by a bundle merge) is appended as `#<record_id>`; without
    one the string is what it always was.
    """
    ref = f"attestation:{attestation.attested_by}@{attestation.attested_at}"
    return f"{ref}#{attestation.record_id}" if attestation.record_id else ref


def attestation_expiry_text(
    attestation: Attestation, framework: str, today: date
) -> str | None:
    """Why `attestation` no longer counts, or None while it is in date.

    `valid_until` is the last good day, so an attestation is still current on it. An
    attestation that carries a `record_id` came from a bundle, so it is renewed by
    re-attesting the record, not by editing the manifest.
    """
    valid_until = attestation.valid_until
    if valid_until is None or valid_until >= today:
        return None
    if attestation.record_id:  # from a bundle: there is no manifest entry to renew
        return (
            f"Attestation expired on {valid_until.isoformat()}. Re-attest the record "
            "to renew it."
        )
    return (
        f"Attestation expired on {valid_until.isoformat()}. Renew it under "
        f"framework_inputs.{framework}.attested in the manifest."
    )


def stale_attestation_warnings(
    attestations: Mapping[str, Attestation],
    requirements: Mapping[str, Any],
    today: date | None = None,
) -> list[str]:
    """Warnings for attestations that carry no `valid_until` and are older than
    their row's `default_ttl_days`. Informational: no status changes.

    An `attested_at` whose first ten characters are not an ISO date, a row the
    map does not know and a row with no TTL are ignored. Sorted by requirement id.
    """
    effective_today = today if today is not None else datetime.now(UTC).date()
    warnings: list[str] = []
    for rid in sorted(attestations):
        attestation = attestations[rid]
        ttl = (requirements.get(rid) or {}).get("default_ttl_days")
        if attestation.valid_until is not None or not isinstance(ttl, int):
            continue
        try:
            attested_on = date.fromisoformat(attestation.attested_at[:10])
        except ValueError:
            continue
        if (effective_today - attested_on).days > ttl:
            advice = (
                "Re-attest the record."
                if attestation.record_id
                else "Re-attest it, or set valid_until on the attestation."
            )
            warnings.append(
                f"{rid}: attested on {attested_on.isoformat()}, more than {ttl} "
                f"days ago. {advice}"
            )
    return warnings


def _attestation_status(
    ref: str, attestations: Mapping[str, Attestation], today: date
) -> ArticleGapStatus:
    # `ref` is the requirement id itself, which is also the key the manifest's
    # framework_inputs.<FW>.attested uses. Pack ids are "<FW>:<id>"; an EU AI
    # Act id ("Art. 4") carries no prefix.
    framework, sep, _ = ref.partition(":")
    if not sep:
        framework = "EU_AI_ACT"
    attestation = attestations.get(ref)
    if attestation is None:
        return _with_honesty(
            ArticleGapStatus(
                article="",
                status=GapStatus.UNVERIFIED,
                source=ArticleGapSource.ATTESTATION,
                evidence_ref="none",
                rationale=(
                    f"No attestation recorded. Add one under "
                    f"framework_inputs.{framework}.attested in the manifest."
                ),
            ),
            confidence=None,
            label=ConfidenceLabel.NOT_ASSESSED,
        )
    expired = attestation_expiry_text(attestation, framework, today)
    # An expired attestation keeps its reference but no longer decides the row.
    return _with_honesty(
        ArticleGapStatus(
            article="",
            status=GapStatus.MET if expired is None else GapStatus.UNVERIFIED,
            source=ArticleGapSource.ATTESTATION,
            evidence_ref=attestation_evidence_ref(attestation),
            rationale=attestation.statement if expired is None else expired,
        ),
        confidence=None,
        label=(
            ConfidenceLabel.ATTESTED
            if expired is None
            else ConfidenceLabel.NOT_ASSESSED
        ),
    )


def role_gated_articles() -> list[str]:
    """Articles that a recorded checker session can move to not applicable."""
    return [a for a, c in load_gap_article_map().items() if c.get("applies_when_any")]


def no_session_hint() -> str:
    """One line for human output when the manifest records no checker session."""
    return (
        f"{len(role_gated_articles())} EU AI Act articles apply only to some roles or "
        "risk tiers and are all listed until a checker session is recorded; run "
        "`opencomplai checker --write-manifest system-manifest.json` to filter them."
    )


def _not_applicable_reason(
    article: str,
    config: dict[str, Any],
    manifest: SystemManifest | None,
    checker_session: CheckerSessionRef | None,
) -> str | None:
    """Why a recorded checker session says `article` does not apply, else None.

    Only obligation ids decide (roles are named in the text, never used). An
    empty `obligation_ids` is unknown (legacy session, out of scope), so no
    article moves. The text has no date or clock (E-14).
    """
    required = config.get("applies_when_any")
    if not required or checker_session is None or not checker_session.obligation_ids:
        return None
    if set(required) & set(checker_session.obligation_ids):
        return None
    reason = (
        f"{article} applies only with checker obligation "
        f"{' or '.join(required)}; checker session {checker_session.session_id} "
        "did not record it"
    )
    roles = (manifest.operator_roles or [manifest.operator_role]) if manifest else []
    roles = [r for r in roles if r]
    return f"{reason} (operator role: {', '.join(roles)})" if roles else reason


# `manifest` sources corroborate too, under a stricter rule of their own: see
# `_apply_manifest_check`.
_CORROBORATING_KINDS = frozenset({"artifact", "evaluator", "scan"})


def _source_enabled(
    source: dict[str, Any], checker_session: CheckerSessionRef | None
) -> bool:
    """A source with `when_obligation_any` runs only for a session that recorded one."""
    gate = source.get("when_obligation_any")
    if not gate:
        return True
    return checker_session is not None and bool(
        set(gate) & set(checker_session.obligation_ids)
    )


#: Start of the rationale of an attested row held at Unverified because none of its
#: corroborating checks ran (the CLI counts rows by it).
NO_CHECK_RAN = "Attested; no corroborating check ran."


def _compose_corroboration(
    attestation_row: ArticleGapStatus | None,
    probes: list[tuple[str, ArticleGapStatus, bool]],
    required: frozenset[str] = frozenset(),
    *,
    uncounted: Mapping[str, str] | None = None,
) -> ArticleGapStatus | None:
    """One candidate for a row with corroborating sources (see `build_gap_report`).

    `probes` holds (ref, row, evidenced) for each corroborating source that ran.
    Any one evidenced source corroborates, unless some sources are `required`
    (a source with `"required": true`): then every required source has to be
    evidenced, or an attested row reads Partial.

    `uncounted` holds the evaluators whose pass does not count, and why. Such a pass
    backed the row in older versions, so in its place the row reads Unverified, not
    Partial, and names every other check that is not met. It is the only softening: a
    warning, a skip or a seed corpus result leaves the row where the other checks put it.
    `corroborated` stays unset, because a gate on `unverified` fails on False.
    """
    uncounted = uncounted or {}
    worst: tuple[str, ArticleGapStatus, bool] | None = None
    for item in probes:
        if (
            worst is None
            or STATUS_SEVERITY[item[1].status] > STATUS_SEVERITY[worst[1].status]
        ):
            worst = item
    if (
        attestation_row is None
        or attestation_row.status != GapStatus.MET
        or attestation_row.source != ArticleGapSource.ATTESTATION
    ):
        # No valid attestation: the probe decides.
        return worst[1] if worst is not None else attestation_row
    if worst is None:
        return attestation_row.model_copy(
            update={
                "status": GapStatus.UNVERIFIED,
                "corroborated": False,
                "rationale": (NO_CHECK_RAN + " " + attestation_row.rationale).strip(),
            }
        )
    unmet = next(
        (
            item
            for item in probes
            if item[0] in required and not item[2] and item[0] not in uncounted
        ),
        None,
    )
    if unmet is not None:
        return attestation_row.model_copy(
            update={
                "status": GapStatus.PARTIAL,
                "corroborated": False,
                "rationale": f"Attested, but the required check '{unmet[0]}' is not "
                f"met. {unmet[1].rationale}",
            }
        )
    pool = [item for item in probes if item[0] in required] or probes
    evidenced = next((item for item in pool if item[2]), None)
    if evidenced is not None and not required & uncounted.keys():
        ref, hit, _ = evidenced
        return attestation_row.model_copy(
            update={
                "corroborated": True,
                "rationale": f"{attestation_row.rationale} Corroborated by "
                f"{hit.evidence_ref} ({ref}).",
            }
        )
    if uncounted:
        failed = [item for item in probes if not item[2] and item[0] not in uncounted]
        parts = [
            attestation_row.rationale,
            *(
                f"{ref} does not back it. Not measured: {why}."
                for ref, why in uncounted.items()
            ),
            *(f"Not met: {ref}. {row.rationale}" for ref, row, _ in failed),
        ]
        return attestation_row.model_copy(
            update={
                "status": GapStatus.UNVERIFIED,
                "rationale": " ".join(parts),
            }
        )
    if worst[1].status != GapStatus.MISSING:
        rationale = f"Attested. {worst[1].rationale}"
    else:
        refs = ", ".join(item[0] for item in probes)
        rationale = f"Attested, no supporting evidence found ({refs})."
    return attestation_row.model_copy(
        update={
            "status": GapStatus.PARTIAL,
            "corroborated": False,
            "rationale": rationale,
        }
    )


def _apply_manifest_check(
    row: ArticleGapStatus | None,
    ref: str,
    check: ArticleGapStatus | None,
    *,
    required: bool = False,
) -> ArticleGapStatus | None:
    """The row after one `manifest` source of a framework pack.

    The check supports a row and never decides it. It starts from a scan (a heuristic)
    or from fields a manifest may have held for years, so it never makes a row Partial:
    a gate can fail on that, and a user who changed nothing must keep passing. An
    undecided row stays Unverified and says what the check found. A Met row stays Met,
    except that a check that reads Unverified takes it to Unverified, and so does a
    `required` one (set once an evaluator of the row ran) that is not Met. Partial and
    Missing rows do not move.
    """
    unsure: dict[str, object] = {
        "status": GapStatus.UNVERIFIED,
        "confidence": None,
        "confidence_label": ConfidenceLabel.NOT_ASSESSED,
    }
    if row is None:
        return check.model_copy(update=unsure) if check is not None else None
    if row.status == GapStatus.UNVERIFIED and check is not None:
        return row.model_copy(
            update={"rationale": f"{row.rationale} {check.rationale}".strip()}
        )
    if row.status != GapStatus.MET or (check is None and not required):
        return row
    holds = check is not None and check.status == GapStatus.MET
    found = check.rationale if check is not None else "It had nothing to read."
    if check is not None and check.status == GapStatus.PARTIAL and not required:
        # A declaration: it neither backs the row nor speaks against it.
        return row.model_copy(update={"rationale": f"{row.rationale} {found}"})
    update: dict[str, object] = (
        {"rationale": f"{row.rationale} Corroborated by {check.evidence_ref} ({ref})."}
        if check is not None and holds
        else {
            **unsure,
            "rationale": f"{row.rationale} The check '{ref}' is not met. {found}",
        }
    )
    if row.source == ArticleGapSource.ATTESTATION:
        update["corroborated"] = holds
    return row.model_copy(update=update)


def build_gap_report(
    system_id: str,
    commit_ref: str,
    risk_result: RiskResult | None = None,
    corroboration_report: CorroborationReport | None = None,
    eval_report: EvalReport | None = None,
    repo_root: Path | None = None,
    requirements: Mapping[str, Any] | None = None,
    attestations: dict[str, Attestation] | None = None,
    *,
    manifest: SystemManifest | None = None,
    checker_session: CheckerSessionRef | None = None,
    today: date | None = None,
    crosswalk: Mapping[str, ArticleGapStatus] | None = None,
    agent_log: AgentLogInput | None = None,
    oversight_evidence: OversightCoverage | None = None,
) -> GapReport:
    """Project rule/obligation/scan/eval/artifact outputs into a per-article gap report.

    `requirements` is a framework pack's requirements map; the EU AI Act
    article map is used when it is omitted. `attestations` (requirement id ->
    Attestation) feeds sources of kind "attestation". `manifest` and
    `checker_session` drive applicability: an article whose `applies_when_any`
    obligation ids are all missing from the session's recorded `obligation_ids`
    moves to `GapReport.not_applicable` (no row, no probe). Without a session,
    or with none recorded, the output is unchanged. A source with
    `when_obligation_any` is skipped unless the session recorded one of those
    obligation ids (GPAI documentation probes), so sessionless output is unchanged.
    A `record` source reads the signed Art. 6(3) exemption record under `repo_root`.
    An `artifact` source with `"role": "supporting"` never lowers a row: it only
    points at evidence it found (a Met row keeps its status and names the file in
    its rationale; an Unverified one stays Unverified and names the file) and is
    silent otherwise.
    `today` (default: the current UTC date) is the date agent mandate expiry is
    compared with.
    A `crosswalk` source takes `crosswalk[ref]` (rows another projection already
    decided, by requirement id) as a deciding source in worst-wins; a ref the
    mapping lacks gives no candidate. Without the mapping it gives none at all.
    An attestation source after a crosswalk row that does not itself come from
    an attestation gives no candidate: the evidence behind that row decides.
    A `manifest` source with ref `uk_agentic` runs the UK_AGENTIC checks
    (`uk_agentic.py`, which reads `agent_log` when given); a check with nothing
    in scope moves its row to `not_applicable`.
    Any other `manifest` source of a pack (a declaration, or a context check, which
    also reads the reports and files of this run: `context_checks.py`) supports a row
    and never decides it, with or without `"role": "corroborating"`
    (`_apply_manifest_check`). In the EU AI Act map a declaration fills an undecided row.
    `oversight_evidence` (off unless supplied) lets the Art. 14 agent row read MET
    when human review records cover every approval-gated action (`oversight_evidence.py`).
    """
    article_map = requirements if requirements is not None else load_gap_article_map()
    articles: list[ArticleGapStatus] = []
    not_applicable: dict[str, str] = {}
    effective_today = today if today is not None else datetime.now(UTC).date()
    supporting_hits: dict[str, ArticleGapStatus | None] = {}  # one probe run per ref
    corroboration_hits: dict[str, tuple[ArticleGapStatus, bool] | None] = {}
    uk_cache: dict[str, Any] = {}  # the UK_AGENTIC checks run once per report
    run_inputs = RunInputs(repo_root, eval_report, corroboration_report)

    for article, config in article_map.items():
        reason = _not_applicable_reason(article, config, manifest, checker_session)
        if reason is not None:
            not_applicable[article] = reason
            continue
        sources = config.get("sources", [])
        row: ArticleGapStatus | None = None
        manifest_row: ArticleGapStatus | None = None
        agent_missing = False
        supporting: list[tuple[str, ArticleGapStatus]] = []
        corroborating = any(
            s.get("role") == "corroborating"
            and s["kind"] in _CORROBORATING_KINDS
            and _source_enabled(s, checker_session)
            and s["ref"] not in STUB_SOURCE_REFS.get(s["kind"], frozenset())
            for s in sources
        )
        corroborating_probes: list[tuple[str, ArticleGapStatus, bool]] = []
        manifest_checks: list[tuple[str, ArticleGapStatus | None, bool]] = []
        evaluated = False  # a deciding evaluator gave this row a candidate
        uncounted: dict[str, str] = {}  # corroborating passes that do not count
        unmeasured: dict[str, str] = {}  # any evaluator of the row, whatever it decides
        required_refs: set[str] = set()
        attestation_row: ArticleGapStatus | None = None
        crosswalk_decides = False
        uk_not_applicable: str | None = None
        uk_not_evaluated = False

        for source in sources:
            kind = source["kind"]
            ref = source["ref"]
            if not _source_enabled(source, checker_session):
                continue
            if ref in STUB_SOURCE_REFS.get(kind, frozenset()):
                continue  # placeholder slot: never a candidate
            result = (
                _evaluator_result(ref, eval_report)
                if kind == "evaluator" and eval_report is not None
                else None
            )
            if result is not None and result.not_measured:
                unmeasured[ref] = result.not_measured
            if corroborating and kind == "attestation":
                if attestation_row is None:
                    attestation_row = _attestation_status(
                        ref, attestations or {}, effective_today
                    )
                continue  # composed with the corroborating probes, below
            if kind in _CORROBORATING_KINDS and source.get("role") == "corroborating":
                probe_row: ArticleGapStatus | None = None
                evidenced = False
                if kind == "artifact":
                    if ref not in corroboration_hits:
                        corroboration_hits[ref] = corroboration_status(
                            ref, repo_root, today
                        )
                    hit = corroboration_hits[ref]
                    if hit is not None:
                        probe_row, evidenced = hit
                else:
                    if kind == "scan" and corroboration_report is not None:
                        probe_row = _scan_status(ref, corroboration_report)
                    elif kind == "evaluator" and eval_report is not None:
                        probe_row = _evaluator_status(ref, eval_report)
                        if (
                            result is not None
                            and result.outcome.value == "pass"
                            and probe_row is not None
                            and probe_row.status is GapStatus.UNVERIFIED
                        ):
                            uncounted[ref] = unmeasured[ref]
                    evidenced = (
                        probe_row is not None and probe_row.status == GapStatus.MET
                    )
                if probe_row is not None:
                    corroborating_probes.append((ref, probe_row, evidenced))
                    if source.get("required") is True:
                        required_refs.add(ref)
                continue  # composed with the attestation, below
            if kind == "artifact" and source.get("role") == "supporting":
                if ref not in supporting_hits:
                    supporting_hits[ref] = supporting_gap_status(ref, repo_root)
                supporting_hit = supporting_hits[ref]
                if supporting_hit is not None:
                    supporting.append((ref, supporting_hit))
                continue  # resolved after the other sources, below
            if (
                kind == "manifest"
                and requirements is not None
                and ref not in (AGENT_SOURCE_REF, UK_AGENTIC_SOURCE_REF)
            ):
                check = (
                    manifest_gap_status(ref, manifest, oversight_evidence, run_inputs)
                    if manifest is not None
                    else None
                )
                manifest_checks.append((ref, check, source.get("required") is True))
                continue  # applied after the deciding sources, below
            candidate: ArticleGapStatus | None = None

            if kind == "rule" and risk_result is not None:
                candidate = _rule_status(ref, risk_result)
            elif kind == "obligation":
                candidate = _obligation_status(ref)
            elif kind == "scan" and corroboration_report is not None:
                candidate = _scan_status(ref, corroboration_report)
            elif kind == "evaluator" and eval_report is not None:
                candidate = _evaluator_status(ref, eval_report)
                evaluated = evaluated or candidate is not None
            elif kind == "artifact":
                candidate = artifact_gap_status(ref, repo_root)
            elif kind == "record" and manifest is not None and repo_root is not None:
                candidate = exemption_record_status(manifest, repo_root)
            elif kind == "attestation":
                # A crosswalk row that was not itself taken from an attestation
                # was decided by the other projection's evidence: an attestation
                # does not override it (it would lower a Met row to Unverified).
                if not crosswalk_decides:
                    candidate = _attestation_status(
                        ref, attestations or {}, effective_today
                    )
            elif kind == "crosswalk" and crosswalk is not None:
                candidate = crosswalk.get(ref)
                crosswalk_decides = (
                    candidate is not None
                    and candidate.source != ArticleGapSource.ATTESTATION
                )
            elif (
                kind == "manifest" and ref == AGENT_SOURCE_REF and manifest is not None
            ):
                # Ordinary worst-wins, not the manifest_row supersession below:
                # an agent PARTIAL must never hide an artifact MISSING.
                candidate = agent_gap_status(
                    article,
                    manifest,
                    corroboration_report,
                    today=effective_today,
                    repo_root=repo_root,
                    oversight=oversight_evidence,
                )
                agent_missing = (
                    candidate is not None and candidate.status == GapStatus.MISSING
                )
            elif (
                kind == "manifest"
                and ref == UK_AGENTIC_SOURCE_REF
                and manifest is not None
            ):
                uk = uk_row_status(
                    article,
                    manifest,
                    corroboration_report,
                    today=effective_today,
                    repo_root=repo_root,
                    agent_log=agent_log,
                    fail_capable=config.get("fail_capable") is not False,
                    _cache=uk_cache,
                )
                if isinstance(uk, NotApplicable):
                    uk_not_applicable = uk.reason
                    continue
                if isinstance(uk, NotEvaluated):
                    uk_not_evaluated = True
                    continue
                candidate = uk
            elif kind == "manifest" and manifest is not None:
                candidate = manifest_gap_status(
                    ref, manifest, oversight=oversight_evidence
                )
                if candidate is not None and manifest_row is None:
                    manifest_row = candidate  # resolved after the loop
                continue

            if candidate is None:
                continue

            if row is None or (
                STATUS_SEVERITY[candidate.status] > STATUS_SEVERITY[row.status]
            ):
                row = candidate

        if uk_not_applicable is not None and row is None:
            not_applicable[article] = uk_not_applicable
            continue
        if uk_not_evaluated and row is None:
            # Not evaluated: the row is left out (never Missing, never failing).
            continue

        if corroborating:
            composed = _compose_corroboration(
                attestation_row,
                corroborating_probes,
                frozenset(required_refs),
                uncounted=uncounted,
            )
            if composed is not None and (
                row is None
                or STATUS_SEVERITY[composed.status] > STATUS_SEVERITY[row.status]
            ):
                row = composed

        # A declaration is the provider's own statement. It fills a gap (no
        # row, UNVERIFIED) and supersedes an artifact probe that found no file
        # (MISSING); against any other row normal worst-wins applies, so it
        # never masks an equal or worse verdict (ties keep the existing row).
        # A received provider pack must never hide an expired mandate: when the
        # agent source is MISSING, the pack row does not replace an artifact MISSING.
        pack_hides_agent = (
            manifest_row is not None
            and manifest_row.evidence_ref == "manifest:imported_provider_pack"
            and agent_missing
        )
        if manifest_row is not None:
            if (
                row is None
                or row.status == GapStatus.UNVERIFIED
                or (
                    row.source == ArticleGapSource.ARTIFACT
                    and row.status == GapStatus.MISSING
                    and not pack_hides_agent
                )
                or STATUS_SEVERITY[manifest_row.status] > STATUS_SEVERITY[row.status]
            ):
                row = manifest_row

        if row is not None:
            # Another source can decide the row: what was not measured is said anyway.
            unsaid = " ".join(
                f"{ref} did not measure {why}."
                for ref, why in unmeasured.items()
                if why not in row.rationale
            )
            if unsaid:
                row = row.model_copy(update={"rationale": f"{row.rationale} {unsaid}"})

        for ref, check, required in manifest_checks:
            row = _apply_manifest_check(
                row, ref, check, required=required and evaluated
            )

        # Supporting evidence only points at a file: it lifts nothing to Met and
        # lowers nothing. Missing and Partial rows are left as they are.
        if supporting:
            found = ", ".join(f"{hit.evidence_ref} ({ref})" for ref, hit in supporting)
            if row is None or row.status == GapStatus.UNVERIFIED:
                # Finding a file is not a verdict: the row stays Unverified (so it
                # fails a gate only under fail_on unverified, like any unattested
                # row) and names the file and how to attest.
                rest = f" {row.rationale}" if row is not None else ""
                row = supporting[0][1].model_copy(
                    update={
                        "status": GapStatus.UNVERIFIED,
                        "confidence": None,
                        "confidence_label": ConfidenceLabel.NOT_ASSESSED,
                        "rationale": f"Evidence found in {found}, not attested. "
                        f"{supporting[0][1].rationale}{rest}",
                    }
                )
            elif row.status == GapStatus.MET:
                # evidence_ref stays: control derivation binds it as the control's
                # evidence, and a changing string would pile up stale references.
                row = row.model_copy(
                    update={
                        "rationale": f"{row.rationale} Supporting evidence also "
                        f"found: {found}."
                    }
                )

        if row is None:
            fallback_kind = sources[0]["kind"] if sources else "rule"
            try:
                source_enum = ArticleGapSource(fallback_kind)
            except ValueError:
                source_enum = ArticleGapSource.RULE
            row = _with_honesty(
                ArticleGapStatus(
                    article=article,
                    status=GapStatus.UNVERIFIED,
                    source=source_enum,
                    evidence_ref="none",
                    rationale="No source data supplied for this article in this run.",
                ),
                confidence=None,
                label=ConfidenceLabel.NOT_ASSESSED,
            )
        else:
            row = row.model_copy(update={"article": article})

        evidence_class = config.get("evidence_class")
        if evidence_class is not None:
            row = row.model_copy(update={"evidence_class": evidence_class})

        articles.append(row)

    return GapReport(
        system_id=system_id,
        commit_ref=commit_ref,
        generated_at=datetime.now(UTC).isoformat(),
        articles=articles,
        **({"not_applicable": not_applicable} if not_applicable else {}),
    )
