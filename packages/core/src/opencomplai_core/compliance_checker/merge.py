"""Merge per-role checker results into one (repeatable ``--entity-type``).

Not vendored: the dashboard drift check does not compare this module. The engine
is evaluated once per role; this module only combines what it already returned.
Rationale lines are generated from result fields only, no legal wording.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from opencomplai_core.compliance_checker.models import ComplianceCheckerResult

#: Art. 53 and 55 bind the provider of the general-purpose AI model, whatever
#: other roles were selected: the question asks whether you place the model on
#: the market. The engine adds them to every role's run, so the rationale lists
#: them under the provider only.
GPAI_PROVIDER_ONLY = frozenset({"gpai_provider", "gpai_systemic_risk"})


@dataclass(frozen=True)
class MergedCheckerResult:
    result: ComplianceCheckerResult
    roles: list[str]
    obligation_ids: list[str]
    rationale: list[str]


def _status(result: ComplianceCheckerResult) -> str:
    if result.is_prohibited:
        return "prohibited"
    if result.is_high_risk:
        return "high risk"
    return "in scope" if result.in_scope else "out of scope"


def _rationale_line(role: str, result: ComplianceCheckerResult) -> str:
    entity = result.effective_entity.value if result.effective_entity else "unknown"
    all_ids = [o.id for o in result.obligations]
    model = [i for i in all_ids if i in GPAI_PROVIDER_ONLY and role != "provider"]
    ids = ", ".join(i for i in all_ids if i not in model) or "none"
    line = f"{role} (effective {entity}): {_status(result)}; obligations: {ids}"
    if model:
        line += f"; general-purpose AI model duties (provider only): {', '.join(model)}"
    return line


def _union_by_id(lists: Sequence[Sequence]) -> list:
    seen: dict[str, object] = {}
    for items in lists:
        for item in items:
            seen.setdefault(item.id, item)
    return list(seen.values())


def _drop_role_notes(
    notes: list, roles: list[str], obligation_ids: set[str], in_scope: bool
) -> list:
    """Drop per-role notes that another selected role contradicts.

    "You become a provider" says nothing to an organisation that also selected
    Provider; the deployer high-risk exception says provider obligations may not
    apply, which is wrong once the merged result carries them; and one role's
    "out of scope" is wrong once another role is in scope.
    """
    drop = set()
    if in_scope:
        drop.add("out_of_scope")
    if "provider" in roles:
        drop.add("become_provider")
    if "provider_high_risk" in obligation_ids:
        drop.add("high_risk_exception")
    return [n for n in notes if n.id not in drop]


def _union_basis(bases: Sequence[dict[str, list[str]]]) -> dict[str, list[str]]:
    merged: dict[str, list[str]] = {}
    for basis in bases:
        for oid, keys in basis.items():
            seen = merged.setdefault(oid, [])
            seen.extend(k for k in keys if k not in seen)
    return merged


def merge_role_results(
    items: Sequence[tuple[str, ComplianceCheckerResult]],
) -> MergedCheckerResult:
    """Combine one checker result per role; a single role is returned unchanged."""
    if not items:
        raise ValueError("merge_role_results needs at least one (role, result) pair")

    per_role: dict[str, ComplianceCheckerResult] = {}
    for role, result in items:
        per_role.setdefault(role, result)
    roles = list(per_role)
    results = list(per_role.values())
    rationale = [_rationale_line(r, res) for r, res in per_role.items()]

    if len(results) == 1:
        merged = results[0]
    else:
        first = results[0]
        path: list[str] = []
        for role, res in per_role.items():
            path.append(f"role:{role}")
            path.extend(res.determination_path)
        obligations = _union_by_id([r.obligations for r in results])
        merged = ComplianceCheckerResult(
            checker_version=first.checker_version,
            in_scope=any(r.in_scope for r in results),
            status_changes=_drop_role_notes(
                _union_by_id([r.status_changes for r in results]),
                roles,
                {o.id for o in obligations},
                any(r.in_scope for r in results),
            ),
            obligations=obligations,
            determination_path=path,
            is_high_risk=any(r.is_high_risk for r in results),
            is_prohibited=any(r.is_prohibited for r in results),
            effective_entity=first.effective_entity,
            answers=dict(first.answers),
            session_id=None,
            obligation_basis=_union_basis([r.obligation_basis for r in results]),
        )
    return MergedCheckerResult(
        result=merged,
        roles=roles,
        obligation_ids=[o.id for o in merged.obligations],
        rationale=rationale,
    )
