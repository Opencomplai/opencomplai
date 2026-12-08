"""Framework pack registry: assess one system against several frameworks.

A pack is either native (a requirements map evaluated by `build_gap_report`)
or derived (a function re-projecting the EU AI Act gap report). The EU AI Act
report is always built first, exactly as `opencomplai gaps` builds it: it is
the evidence base for derived packs and the legacy `gap_report`.

Requirement ids other than the EU AI Act's are prefixed "<FW>:<id>", so the
framework of any row or control is read from its id. See
docs/adr/ADR-framework-packs.md.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from functools import cache
from pathlib import Path
from typing import Any, Literal, cast

from opencomplai_core.applicability import applicability_outcome, declared_scope_keys
from opencomplai_core.gap_report import build_gap_report, load_gap_article_map
from opencomplai_core.models import (
    ArticleGapStatus,
    Attestation,
    CorroborationReport,
    EvalReport,
    FrameworkInputs,
    FrameworkReport,
    GapReport,
    GapStatus,
    GateResult,
    RiskResult,
    SystemManifest,
)
from opencomplai_core.nist_rmf_report import (
    attestable_subcategories,
    nist_rmf_as_gap_report,
)
from opencomplai_core.oversight_evidence import OversightCoverage
from opencomplai_core.pack_registry import discover_packs, pack_dir, pack_label
from opencomplai_core.uk_agentic import AgentLogInput

_DATA_DIR = Path(__file__).resolve().parent / "data"

EU_AI_ACT = "EU_AI_ACT"
ISO_27090 = "ISO_IEC_27090"
# Framework keys of a custom controls pack all start with this (custom_pack.py).
CUSTOM_FRAMEWORK_PREFIX = "CUSTOM_"


@dataclass(frozen=True)
class FrameworkPack:
    id: str
    label: str
    disclaimer_ref: str = "DISCLAIMER_V2"
    # Exactly one of `requirements` (native) and `derive` (derived) is set.
    requirements: Path | None = None
    # Called with the EU AI Act report, the pack's attestations and the date
    # attestation expiry is judged on (None: today).
    derive: (
        Callable[[GapReport, Mapping[str, Attestation], date | None], GapReport] | None
    ) = None
    # A derived pack's requirement ids that take an attestation.
    attestable: Callable[[], set[str]] | None = None
    # A hybrid pack runs the native path with the EU re-projection (the same
    # `derive` function) as the rows of its `crosswalk` sources.
    hybrid: bool = False
    # Data a pack reads besides its requirements map, for data_version.
    data_files: tuple[Path, ...] = ()
    # A native pack's requirements map held in memory instead of a file (a
    # custom controls pack). Set instead of `requirements`, never with it.
    requirements_data: Mapping[str, Any] | None = field(
        default=None, compare=False, hash=False
    )
    # pack.json "gate_adds_target": gating the pack makes it a target (UK_AGENTIC).
    gate_adds_target: bool = False


def _build_registry() -> dict[str, FrameworkPack]:
    registry: dict[str, FrameworkPack] = {}
    for meta in discover_packs():
        base = pack_dir(meta["id"])
        derived = meta["kind"] == "derived"
        hybrid = meta["kind"] == "hybrid"
        registry[meta["id"]] = FrameworkPack(
            meta["id"],
            pack_label(meta),
            meta["disclaimer_ref"],
            requirements=(
                (base / meta["requirements"]).resolve()
                if meta["requirements"]
                else None
            ),
            derive=nist_rmf_as_gap_report if derived or hybrid else None,
            attestable=attestable_subcategories if derived or hybrid else None,
            hybrid=hybrid,
            data_files=tuple((base / rel).resolve() for rel in meta["data_files"]),
            gate_adds_target=meta.get("gate_adds_target") is True,
        )
    return registry


FRAMEWORKS: dict[str, FrameworkPack] = _build_registry()

# The statuses each level fails on. "unverified" also fails an Unverified row
# that only an attestation can decide (see `gate_failures`).
_FAIL_ON: dict[str, frozenset[GapStatus]] = {
    "missing": frozenset({GapStatus.MISSING}),
    "partial": frozenset({GapStatus.MISSING, GapStatus.PARTIAL}),
    "unverified": frozenset({GapStatus.MISSING, GapStatus.PARTIAL}),
}


def framework_of(requirement_id: str) -> str:
    """Framework key of a requirement id; unprefixed ids are the EU AI Act's."""
    framework, sep, _ = requirement_id.partition(":")
    return framework if sep else EU_AI_ACT


def _require_known(frameworks: Sequence[str], what: str) -> None:
    unknown = [fw for fw in frameworks if fw not in FRAMEWORKS]
    if unknown:
        hint = (
            " (load it with --custom-pack)"
            if any(fw.startswith(CUSTOM_FRAMEWORK_PREFIX) for fw in unknown)
            else ""
        )
        raise ValueError(
            f"unknown {what} {', '.join(unknown)}; known frameworks: "
            f"{', '.join(FRAMEWORKS)}{hint}"
        )


def resolve_targets(
    manifest: SystemManifest, cli_targets: Sequence[str] | None = None
) -> list[str]:
    """Frameworks to assess, in order and without duplicates.

    CLI targets replace the manifest's; otherwise `compliance_targets`, else
    the single `compliance_target`.
    """
    targets = (
        cli_targets or manifest.compliance_targets or [str(manifest.compliance_target)]
    )
    _require_known(targets, "compliance target")
    return list(dict.fromkeys(targets))


def eu_in_scope(manifest: SystemManifest, targets: Sequence[str]) -> bool:
    """False only when the EU AI Act is out of this run and the manifest says so.

    That is: no target is the EU AI Act or derived from it (NIST AI RMF), and the
    manifest leaves `compliance_target` out and names no such framework in
    `compliance_targets`. A manifest that writes `compliance_target`, as `init`
    does, keeps the EU AI Act output whatever its other targets.
    """

    def uses_eu(keys: Sequence[str]) -> bool:
        return any(
            k == EU_AI_ACT or (k in FRAMEWORKS and FRAMEWORKS[k].derive is not None)
            for k in keys
        )

    if uses_eu(targets) or "compliance_target" in manifest.model_fields_set:
        return True
    return not manifest.compliance_targets or uses_eu(manifest.compliance_targets)


@cache
def load_requirements_map(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def pack_requirements(pack: FrameworkPack) -> Mapping[str, Any] | None:
    """A native pack's requirements map, from memory or from its file; None for
    a derived pack."""
    if pack.requirements_data is not None:
        return pack.requirements_data
    if pack.requirements is None:
        return None
    return load_requirements_map(pack.requirements)


def requirement_title(requirement_id: str) -> str | None:
    """Human text for a requirement id, or None when none is known. Never raises.

    NIST AI RMF rows have no short title in the data, so the subcategory's
    `outcome` is used. Native packs use the `title` of their requirements map.
    """
    framework = framework_of(requirement_id)
    if framework == "NIST_AI_RMF":
        # Lazy: avoids an import cycle through nist_rmf_report.
        from opencomplai_core.nist_ai_rmf_subcategories import get_subcategories

        entry = get_subcategories().get(requirement_id.partition(":")[2])
        return entry.outcome if entry else None
    pack = FRAMEWORKS.get(framework)
    requirements = pack_requirements(pack) if pack is not None else None
    if requirements is None:
        return None
    entry = requirements.get(requirement_id)
    return entry.get("title") if isinstance(entry, dict) else None


def data_version(pack: FrameworkPack) -> str:
    """Short hash of the pack's data, independent of line endings and key order."""
    paths = ([pack.requirements] if pack.requirements else []) + list(pack.data_files)
    parsed: list[Any] = [json.loads(path.read_text(encoding="utf-8")) for path in paths]
    if pack.requirements_data is not None:
        parsed.insert(0, pack.requirements_data)
    blob = json.dumps(parsed, sort_keys=True).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()[:12]


def _scope_exclusions(
    fw: str, requirements: Mapping[str, Any], inputs: FrameworkInputs
) -> dict[str, str]:
    """Rows of a native pack that the manifest's scope takes out, with reasons.

    A row's `scope_out` lists groups of answer keys; the row goes when every
    answer of any one group is false (an unanswered key never counts). A row
    with an attestation stays: the provider says it applies.
    """
    scope = inputs.scope
    if scope is None:
        return {}
    prefix = f"framework_inputs.{fw}.scope"
    declared = declared_scope_keys(fw)
    out: dict[str, str] = {}
    for rid, config in requirements.items():
        if rid in inputs.attested:
            continue
        for group in config.get("scope_out", []):
            if all(scope.answer(key) is False for key in group):
                says = " and ".join(declared[key]["false_means"] for key in group)
                answers = ", ".join(f"{prefix}.{key} = false" for key in group)
                out[rid] = (
                    f"Not applicable: the manifest's scope says the system {says} "
                    f"({answers})."
                )
                break
    return out


def _attestable_ids(requirements: Mapping[str, Any]) -> set[str]:
    """Ids of the rows that take an attestation: those with an attestation source."""
    return {
        rid
        for rid, config in requirements.items()
        if any(s["kind"] == "attestation" for s in config.get("sources", []))
    }


def attestable_ids(fw: str) -> frozenset[str]:
    """Ids of `fw`'s rows that take an attestation: the keys
    `framework_inputs.<fw>.attested` accepts. Empty for an unknown framework."""
    pack = FRAMEWORKS.get(fw)
    if pack is None:
        return frozenset()
    if pack.attestable is not None:
        return frozenset(pack.attestable())
    requirements = pack_requirements(pack)
    if requirements is None:
        return frozenset()
    return frozenset(_attestable_ids(requirements))


def _require_attestable(
    fw: str, attested: Mapping[str, Attestation], attestable: set[str]
) -> None:
    for rid in attested:
        if rid not in attestable:
            raise ValueError(
                f"framework_inputs.{fw}.attested: {rid!r} is not a {fw} "
                "requirement that takes an attestation"
            )


def evaluate_targets(
    manifest: SystemManifest,
    targets: Sequence[str],
    *,
    commit_ref: str,
    risk_result: RiskResult | None = None,
    corroboration_report: CorroborationReport | None = None,
    eval_report: EvalReport | None = None,
    repo_root: Path | None = None,
    today: date | None = None,
    agent_log: AgentLogInput | None = None,
    oversight_evidence: OversightCoverage | None = None,
) -> dict[str, FrameworkReport]:
    """One FrameworkReport per framework, the EU AI Act's always first.

    The EU AI Act entry is present even when it is not a target, because its
    report is the legacy `gap_report`. Other entries follow in target order;
    rows the manifest excludes, and rows a native pack's `scope_out` takes out
    given `framework_inputs.<FW>.scope`, move from `report.articles` to
    `excluded`; an explicit exclusion keeps its own reason over a generated one.
    `framework_inputs.EU_AI_ACT.attested` reaches the EU report for the
    articles that take an attestation (Art. 4 and Art. 20); the EU AI Act takes no
    `excluded` and no `scope`.
    A `framework_inputs` key that starts with CUSTOM_ and is not a registered pack
    (a custom pack not loaded in this run) is skipped, not refused.
    Raises ValueError on an unknown framework, EU AI Act `excluded` or `scope`,
    an excluded/attested id the framework does not have, or a blank
    exclusion justification. `today` (default: the current UTC date) is the
    date an attestation's `valid_until` is compared with; it is resolved once
    here, so one run never judges an expiry differently per framework.
    `agent_log` (a decision log verified once by the caller) reaches native
    packs only (UK_AGENTIC UKA-02/UKA-08); the EU AI Act report never reads it.
    `oversight_evidence` (off unless supplied) reaches every report's Art. 14 agent row.
    """
    today = today or datetime.now(UTC).date()
    _require_known(targets, "compliance target")
    # Attestations of a custom pack travel in the manifest: one that is not
    # loaded in this run is left alone rather than refused.
    _require_known(
        [
            fw
            for fw in manifest.framework_inputs
            if fw in FRAMEWORKS or not fw.startswith(CUSTOM_FRAMEWORK_PREFIX)
        ],
        "framework in framework_inputs",
    )
    eu_inputs = manifest.framework_inputs.get(EU_AI_ACT, FrameworkInputs())
    if eu_inputs.excluded or eu_inputs.scope is not None:
        raise ValueError(
            "framework_inputs.EU_AI_ACT supports only `attested`: EU AI Act "
            "exclusions and scope are not part of the EU gap report"
        )
    _require_attestable(
        EU_AI_ACT, eu_inputs.attested, _attestable_ids(load_gap_article_map())
    )

    eu = build_gap_report(
        system_id=manifest.system_id,
        commit_ref=commit_ref,
        risk_result=risk_result,
        corroboration_report=corroboration_report,
        eval_report=eval_report,
        repo_root=repo_root,
        attestations=eu_inputs.attested,
        manifest=manifest,
        checker_session=manifest.checker_session,
        today=today,
        oversight_evidence=oversight_evidence,
    )
    eu_pack = FRAMEWORKS[EU_AI_ACT]
    reports = {
        EU_AI_ACT: FrameworkReport(
            framework=EU_AI_ACT,
            label=eu_pack.label,
            data_version=data_version(eu_pack),
            disclaimer_ref=eu_pack.disclaimer_ref,
            report=eu,
        )
    }

    for fw in dict.fromkeys(targets):
        if fw == EU_AI_ACT:
            continue
        pack = FRAMEWORKS[fw]
        inputs = manifest.framework_inputs.get(fw, FrameworkInputs())
        out_of_scope: dict[str, str] = {}
        if inputs.scope is not None:
            declared = declared_scope_keys(fw)
            for name in [
                *type(inputs.scope).model_fields,
                *(inputs.scope.model_extra or {}),
            ]:
                if name not in declared:
                    raise ValueError(
                        f"framework_inputs.{fw}.scope: {name!r} is not a scope "
                        f"key of {fw} (declared: {', '.join(sorted(declared))})"
                    )
        outcome = applicability_outcome(
            fw, inputs.scope.answers() if inputs.scope is not None else {}
        )
        if pack.derive is not None and not pack.hybrid:
            report = pack.derive(eu, inputs.attested, today)
            attestable: set[str] = pack.attestable() if pack.attestable else set()
        else:
            requirements = pack_requirements(pack)
            if requirements is None:
                raise ValueError(f"framework {fw} has no requirements data")
            crosswalk = None
            if pack.hybrid and pack.derive is not None:
                crosswalk = {
                    row.article: row
                    for row in pack.derive(eu, inputs.attested, today).articles
                }
            report = build_gap_report(
                system_id=manifest.system_id,
                commit_ref=commit_ref,
                risk_result=risk_result,
                corroboration_report=corroboration_report,
                eval_report=eval_report,
                repo_root=repo_root,
                requirements=requirements,
                attestations=inputs.attested,
                manifest=manifest,
                checker_session=manifest.checker_session,
                today=today,
                crosswalk=crosswalk,
                agent_log=agent_log,
                oversight_evidence=oversight_evidence,
            )
            attestable = (
                pack.attestable()
                if pack.hybrid and pack.attestable
                else _attestable_ids(requirements)
            )
            out_of_scope = _scope_exclusions(fw, requirements, inputs)

        ids = {row.article for row in report.articles}
        for rid, reason in inputs.excluded.items():
            if rid not in ids:
                raise ValueError(
                    f"framework_inputs.{fw}.excluded: {rid!r} is not a {fw} requirement"
                )
            if not reason.strip():
                raise ValueError(
                    f"framework_inputs.{fw}.excluded: {rid!r} needs a justification"
                )
        _require_attestable(fw, inputs.attested, attestable)

        if outcome is not None and outcome[0] == "not_applicable":
            why = outcome[1] or "the framework does not apply to the system"
            not_applicable = {
                row.article: f"Not applicable: {why}"
                for row in report.articles
                if row.article not in inputs.attested
            }
            out_of_scope = {**out_of_scope, **not_applicable}

        excluded = {**out_of_scope, **inputs.excluded}
        kept = [
            row.model_copy(update={"disclaimer_ref": pack.disclaimer_ref})
            for row in report.articles
            if row.article not in excluded
        ]
        reports[fw] = FrameworkReport(
            framework=fw,
            label=pack.label,
            data_version=data_version(pack),
            derived_from=EU_AI_ACT if pack.derive is not None else None,
            disclaimer_ref=pack.disclaimer_ref,
            applicability=(
                {"outcome": outcome[0], "reason": outcome[1]} if outcome else None
            ),
            excluded={
                row.article: excluded[row.article]
                for row in report.articles
                if row.article in excluded
            },
            report=report.model_copy(update={"articles": kept}),
        )
    return reports


def gate_added_targets(frameworks: Sequence[str], targets: Sequence[str]) -> list[str]:
    """The targets with every gated pack whose pack.json says
    `"gate_adds_target": true` appended (D-07). Other gates are unchanged, so a
    gated framework that is not a target still fails `validate_gate`."""
    added = [
        fw
        for fw in frameworks
        if fw not in targets and fw in FRAMEWORKS and FRAMEWORKS[fw].gate_adds_target
    ]
    return list(dict.fromkeys([*targets, *added]))


def fail_capable(requirement_id: str) -> bool:
    """False for a row whose requirements entry says `"fail_capable": false`: it
    never fails a gate, at any fail_on level. Absent means true (D-08), so every
    pack without the key behaves exactly as before."""
    pack = FRAMEWORKS.get(framework_of(requirement_id))
    requirements = pack_requirements(pack) if pack is not None else None
    if requirements is None:
        return True
    entry = requirements.get(requirement_id)
    return not (isinstance(entry, dict) and entry.get("fail_capable") is False)


def all_rows_fail_capable(fw: str) -> bool:
    pack = FRAMEWORKS.get(fw)
    requirements = pack_requirements(pack) if pack is not None else None
    return requirements is None or all(
        not (isinstance(e, dict) and e.get("fail_capable") is False)
        for e in requirements.values()
    )


def validate_gate(
    frameworks: Sequence[str], fail_on: str, targets: Sequence[str]
) -> None:
    """Raise ValueError unless fail_on is valid and every gated framework is a
    known target other than the EU AI Act."""
    if fail_on not in _FAIL_ON:
        raise ValueError(
            f"fail_on must be one of {', '.join(_FAIL_ON)}, not {fail_on!r}"
        )
    if EU_AI_ACT in frameworks:
        raise ValueError("EU_AI_ACT cannot be gated: its controls already gate")
    not_targets = [fw for fw in frameworks if fw not in targets]
    _require_known(not_targets, "gated framework")
    if not_targets:
        raise ValueError(
            f"gated framework(s) not among the compliance targets: "
            f"{', '.join(not_targets)}"
        )


def attestation_only_ids(fw: str) -> frozenset[str]:
    """Ids of the rows of a native pack that only an attestation can decide; the
    rows an exclusion may apply to.

    Every source that could give a verdict is an attestation; an artifact
    marked "supporting" only points at a file and is ignored. A derived pack
    (NIST AI RMF) has none, and neither does an unknown framework.
    """
    pack = FRAMEWORKS.get(fw)
    requirements = pack_requirements(pack) if pack is not None else None
    if requirements is None:
        return frozenset()
    return frozenset(
        rid
        for rid, config in requirements.items()
        if {
            s["kind"]
            for s in config.get("sources", [])
            if not (s["kind"] == "artifact" and s.get("role") == "supporting")
        }
        == {"attestation"}
    )


def _declared_pass(fw: str, row: ArticleGapStatus) -> bool:
    """T42p (Compliance): a UK_AGENTIC Partial row with no warning codes is
    PASS (declared, not verified) and never fails a gate, even under
    `--gate-fail-on partial`. Other frameworks keep their Partial semantics."""
    return (
        fw == "UK_AGENTIC" and row.status is GapStatus.PARTIAL and not row.warning_codes
    )


def gate_failures(
    reports: dict[str, FrameworkReport], frameworks: Sequence[str], fail_on: str
) -> list[str]:
    """Ids of gated rows that fail, in report order.

    A row fails when it is Missing, or Missing/Partial with fail_on "partial" or
    "unverified". With "unverified" a row that only an attestation can decide
    also fails while it is Unverified, that is when it has no attestation or
    the attestation has expired, and so does a row that is attested but that no
    corroborating check backed (it keeps the attestation as its source). Every
    other Unverified row, and every NIST AI RMF row, never fails on being
    Unverified. Excluded rows are no longer in the report, and Met never fails.
    A row whose pack data says `"fail_capable": false` never fails (D-08). A
    fail-capable row with run_state "error" (its check crashed) always fails.
    """
    validate_gate(frameworks, fail_on, list(reports))
    failing = _FAIL_ON[fail_on]
    failed: list[str] = []
    for fw, framework_report in reports.items():
        if fw not in frameworks:
            continue
        unattested = (
            attestation_only_ids(fw) if fail_on == "unverified" else frozenset()
        )
        check_capable = not all_rows_fail_capable(fw)
        failed.extend(
            row.article
            for row in framework_report.report.articles
            if (not check_capable or fail_capable(row.article))
            and (
                (row.status in failing and not _declared_pass(fw, row))
                # A gated check that errored never passes silently (whatever
                # fail_on is); only UK_AGENTIC rows carry run_state.
                or row.run_state == "error"
                or (
                    fail_on == "unverified"
                    and row.status is GapStatus.UNVERIFIED
                    and (
                        row.article in unattested
                        or (row.corroborated is False and fw != "NIST_AI_RMF")
                    )
                )
            )
        )
    return failed


def gate_results(
    reports: dict[str, FrameworkReport], frameworks: Sequence[str], fail_on: str
) -> list[GateResult]:
    """One entry per gated framework for the artifact's optional `gates` field
    (D-12): `failed_controls` is that framework's subset of `gate_failures`,
    `waived_controls` its manifest exclusions (none for UK_AGENTIC in the beta)."""
    failed = gate_failures(reports, frameworks, fail_on)
    out: list[GateResult] = []
    for fw in dict.fromkeys(frameworks):
        if fw not in reports:
            continue
        mine = [rid for rid in failed if framework_of(rid) == fw]
        out.append(
            GateResult(
                framework=fw,
                gated=True,
                passed=not mine,
                fail_on=cast("Literal['missing', 'partial', 'unverified']", fail_on),
                failed_controls=mine,
                waived_controls=sorted(reports[fw].excluded),
            )
        )
    return out


def acceptance_gate_failures(
    report: GapReport, fail_on: str = "missing", skip: Sequence[str] = ("Art. 6",)
) -> list[str]:
    """Ids of EU rows that fail for an accepted high-risk system, in report order.

    Art. 6 is skipped: its row is sourced from the very rule the acceptance
    covers, so counting it would make acceptance unreachable. Not `gate_failures`:
    `validate_gate` keeps rejecting EU_AI_ACT for `--gate`.
    """
    failing = _FAIL_ON[fail_on]
    return [
        row.article
        for row in report.articles
        if row.status in failing and row.article not in skip
    ]
