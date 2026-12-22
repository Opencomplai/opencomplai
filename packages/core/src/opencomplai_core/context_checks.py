"""Context checks behind the NIST AI RMF pack (docs/adr/ADR-nist-ai-rmf-native-evaluators.md).

Each check is a `manifest` source ref. It reads what one run already holds (the
manifest, the evaluation report, the scan report) and the files under the repo
root, and returns a gap row, or None when the input it starts from was not given:
None adds nothing to a row. Deterministic: no network, no clock, no model.

What a check returns is how well its own question is answered, not the status of the
row: a declaration alone reads Partial at most, and Met needs something besides it (an
evaluation run with its document, a model card, a register or a pin file that names
what the scan found). No check reads Missing. On the row the check is support only, and
it fails no gate for a user who changed nothing: see `gap_report._apply_manifest_check`.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from opencomplai_core.gap_probes import evidenced_files, read_document
from opencomplai_core.models import (
    ArticleGapSource,
    ArticleGapStatus,
    ConfidenceLabel,
    CorroborationReport,
    EvalReport,
    EvidenceItem,
    EvidenceScope,
    GapStatus,
    SignalCategory,
    SystemManifest,
)
from opencomplai_core.scanner.ai_endpoint_policy import label_provider

# Code that ships, or may ship. Tests, examples, docs and vendored code do not count.
_SCOPES = frozenset({EvidenceScope.PROD, EvidenceScope.UNKNOWN})


@dataclass(frozen=True)
class RunInputs:
    """What a run supplied besides the manifest; any of it may be absent."""

    repo_root: Path | None = None
    eval_report: EvalReport | None = None
    corroboration_report: CorroborationReport | None = None


def _row(
    ref: str,
    status: GapStatus,
    source: ArticleGapSource,
    rationale: str,
    evidence_ref: str = "",
) -> ArticleGapStatus:
    declared = source is ArticleGapSource.MANIFEST or status is GapStatus.UNVERIFIED
    return ArticleGapStatus(
        article="",
        status=status,
        source=source,
        evidence_ref=evidence_ref or f"manifest:{ref}",
        rationale=rationale,
        confidence=None if declared else 0.6,
        confidence_label=(
            ConfidenceLabel.NOT_ASSESSED
            if declared
            else ConfidenceLabel.HEURISTIC_ESTIMATE
        ),
    )


def _mentions(text: str, name: str) -> bool:
    """`name` as whole words in `text`; case and the separators in it do not matter."""
    words = re.findall(r"[a-z0-9]+", name.casefold())
    if not words:
        return False
    body = r"[\W_]*".join(words)
    return bool(re.search(rf"(?<![a-z0-9]){body}(?![a-z0-9])", text.casefold()))


def _texts(ref: str, repo_root: Path | None) -> tuple[list[str], str]:
    """(paths, joined text) of the files that hold evidence for a probe.

    An evaluation report this tool wrote is left out: a run must not read its own
    output from an earlier run as somebody's document."""
    if repo_root is None:
        return [], ""
    texts = {
        rel: read_document(repo_root, rel) for rel in evidenced_files(ref, repo_root)
    }
    kept = {rel: t for rel, t in texts.items() if '"threshold_policy_hash"' not in t}
    return list(kept), "\n".join(kept.values())


def _tevv_record(manifest: SystemManifest, run: RunInputs) -> ArticleGapStatus | None:
    """Met with all three parts, else silent: every run that passes a sample set
    reaches this check, so an incomplete record must not lower the row."""
    report = run.eval_report
    if report is None:
        return None
    ran = [r.evaluator_id for r in report.results if r.measured]
    metrics = sorted(manifest.performance_metrics)
    if not ran or not metrics:
        return None
    paths, text = _texts("evaluation_evidence", run.repo_root)
    if not all(_mentions(text, m) for m in metrics):
        return None
    return _row(
        "tevv_record",
        GapStatus.MET,
        ArticleGapSource.ARTIFACT,
        f"Evaluation run on set '{report.eval_set_id}' (evaluator set "
        f"{report.eval_set_version}, limits {report.threshold_policy_hash[:19]}): "
        f"{', '.join(ran)}. Evaluation document: {paths[0]}; it names every "
        f"declared metric ({', '.join(metrics)}).",
        paths[0],
    )


def _metrics_rationale(
    manifest: SystemManifest, run: RunInputs
) -> ArticleGapStatus | None:
    text = (manifest.metrics_appropriateness_rationale or "").strip()
    if not text:
        return None
    metrics = sorted(manifest.performance_metrics)
    unnamed = [m for m in metrics if not _mentions(text, m)]
    if metrics and not unnamed:
        return _row(
            "metrics_rationale",
            GapStatus.PARTIAL,  # never Met: a declaration is not evidence
            ArticleGapSource.MANIFEST,
            "The manifest says why its metrics fit the purpose and names each one "
            f"({', '.join(metrics)}). A declaration only; not verified.",
        )
    return _row(
        "metrics_rationale",
        GapStatus.UNVERIFIED,
        ArticleGapSource.MANIFEST,
        "metrics_appropriateness_rationale is set, but "
        + (
            f"does not name {', '.join(unnamed)}."
            if unnamed
            else "performance_metrics declares no metric for it to explain."
        ),
    )


def _limits_documented(
    manifest: SystemManifest, run: RunInputs
) -> ArticleGapStatus | None:
    count = sum(bool(item.strip()) for item in manifest.known_limitations)
    if not count:
        return None  # a model card alone is the row's supporting source already
    cards, _ = _texts("model_card", run.repo_root)
    return _row(
        "limits_documented",
        GapStatus.MET if cards else GapStatus.PARTIAL,
        ArticleGapSource.MANIFEST,
        f"{count} known limitation(s) declared in the manifest; model card with a "
        f"limitations section: {cards[0] if cards else 'not found'}.",
        cards[0] if cards else "",
    )


def _deactivation_path(
    manifest: SystemManifest, run: RunInputs
) -> ArticleGapStatus | None:
    block = manifest.human_oversight
    if block is None:
        return None
    # The field is optional and defaults to false: left out, it is unknown, not "no".
    unset = sum("can_intervene" not in role.model_fields_set for role in block.roles)
    can = sum(role.can_intervene for role in block.roles)
    escalation = bool((block.escalation or "").strip())
    return _row(
        "deactivation_path",
        # Partial is the ceiling: no recorded stop is read yet. A plain "no" for every
        # role is not Missing: the manifest may have said so for years.
        GapStatus.PARTIAL if can and escalation else GapStatus.UNVERIFIED,
        ArticleGapSource.MANIFEST,
        f"Human oversight declared: {can} of {len(block.roles)} role(s) can "
        "intervene"
        + (
            ", every role is declared as not able to intervene"
            if not can and not unset
            else ""
        )
        + (f", {unset} role(s) do not say (can_intervene)" if unset else "")
        + f", escalation path {'declared' if escalation else 'not declared'}. "
        "A declaration only; no recorded stop or override was read.",
    )


def _add_component(
    components: dict[str, set[str]], item: EvidenceItem, label: str, by_provider: bool
) -> None:
    """Record the component behind a scan label, or nothing when it names none.

    An endpoint label is a host or the name of a variable, so it counts as its
    provider, and not at all when that is not known."""
    provider = label_provider(label)
    if provider is None and item.category is SignalCategory.INFERENCE_ENDPOINT:
        return
    if label == "embedding":  # a word in a notebook cell, not a package
        return
    if provider is None or not by_provider:
        components.setdefault(label, set()).add(label)
        return
    spelled = provider.replace("huggingface", "hugging face")
    components.setdefault(provider, set()).update({label, spelled, f"{spelled} ai"})


def _coverage(
    ref: str,
    run: RunInputs,
    categories: frozenset[SignalCategory],
    probe: str,
    where: str,
    *,
    by_provider: bool = False,
) -> ArticleGapStatus | None:
    """Whether the files behind `probe` name every detected component.

    A register names providers and a pin file names packages, so `by_provider` also
    accepts the provider of an SDK. A component that is not named reads Unverified."""
    if run.corroboration_report is None or run.repo_root is None:
        return None
    items = [
        item
        for item in run.corroboration_report.evidence
        if item.category in categories and item.scope in _SCOPES
    ]
    if not items:
        return None
    # The scan also reads OPENAI_API_KEY inside AZURE_OPENAI_API_KEY, on the same line.
    azure = {
        location
        for item in items
        if item.token_label == "azure_openai_api_key"
        for location in item.locations
    }
    components: dict[str, set[str]] = {}  # component -> the names that count as it
    for item in items:
        label = item.token_label.partition("@")[0]  # may carry "@category"
        if (
            not re.search(r"[A-Za-z0-9]", label)
            or label == item.token_hash
            or label.startswith("sha256:")
        ):
            return _row(
                ref,
                GapStatus.UNVERIFIED,
                ArticleGapSource.SCAN,
                f"The scan report hides what it detected, so {where} cannot be compared.",
                item.evidence_id,
            )
        if label == "openai_api_key" and azure.issuperset(item.locations):
            continue
        _add_component(components, item, label, by_provider)
    if not components:
        return None
    paths, text = _texts(probe, run.repo_root)
    absent = sorted(
        component
        for component, names in components.items()
        if not any(_mentions(text, name) for name in names)
    )
    return _row(
        ref,
        GapStatus.UNVERIFIED if absent else GapStatus.MET,
        ArticleGapSource.SCAN,
        f"The scan found {len(components)} third-party component(s); {where} "
        f"({paths[0] if paths else 'not found'}) names "
        f"{len(components) - len(absent)}."
        + (f" Not named: {', '.join(absent)}." if absent else "")
        + " A text match only.",
        paths[0] if paths else items[0].evidence_id,
    )


# MODEL_ARTIFACT is in neither check: its label is a file extension, which does not say
# who made the model.
def _vendor_coverage(
    manifest: SystemManifest, run: RunInputs
) -> ArticleGapStatus | None:
    return _coverage(
        "vendor_coverage",
        run,
        frozenset(
            {
                SignalCategory.AI_SDK,
                SignalCategory.INFERENCE_ENDPOINT,
                SignalCategory.LLM_ORCHESTRATION,
            }
        ),
        "vendor_register",
        "the vendor register",
        by_provider=True,
    )


def _pin_coverage(manifest: SystemManifest, run: RunInputs) -> ArticleGapStatus | None:
    return _coverage(
        "pin_coverage",
        run,
        frozenset({SignalCategory.AI_SDK}),
        "ai_supply_chain_pins",
        "a file with a hash, an SBOM header or a pinned revision",
    )


CONTEXT_CHECKS: dict[
    str, Callable[[SystemManifest, RunInputs], ArticleGapStatus | None]
] = {
    "tevv_record": _tevv_record,
    "metrics_rationale": _metrics_rationale,
    "limits_documented": _limits_documented,
    "deactivation_path": _deactivation_path,
    "vendor_coverage": _vendor_coverage,
    "pin_coverage": _pin_coverage,
}
