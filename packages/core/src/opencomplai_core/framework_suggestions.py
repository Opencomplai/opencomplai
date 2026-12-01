"""Suggestions read from the manifest for a framework pack: never applied.

A suggestion points at an answer or a link the manifest makes evident. It
changes no row, no status and no gate: the person confirms it by recording the
answer (`opencomplai scope`) or an attestation themselves. A key the person has
already answered is never suggested again, so their answer always wins.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

from opencomplai_core.applicability import declared_scope_keys
from opencomplai_core.frameworks import (
    FRAMEWORKS,
    _scope_exclusions,
    pack_requirements,
)
from opencomplai_core.models import FrameworkInputs, FrameworkScope, SystemManifest


@dataclass(frozen=True)
class ScopeSuggestion:
    """One scope answer the manifest makes evident, and the rows it would take out."""

    key: str
    answer: bool
    reason: str
    would_take_out: tuple[str, ...]

    def as_dict(self, fw: str) -> dict[str, Any]:
        return {
            "key": self.key,
            "answer": self.answer,
            "reason": self.reason,
            "would_take_out": list(self.would_take_out),
            "text": self.describe(fw),
        }

    def describe(self, fw: str) -> str:
        rows = ", ".join(r.partition(":")[2] or r for r in self.would_take_out)
        return (
            f"scope.{self.key} = {str(self.answer).lower()}: {self.reason} "
            f"Not applied. It would take out {rows}; once you have confirmed it, "
            f"record it with `opencomplai scope {fw} --answer {self.key}="
            f"{'yes' if self.answer else 'no'}`."
        )


def _evident_answers(manifest: SystemManifest) -> dict[str, tuple[bool, str]]:
    """Scope key -> (answer, reason) for what the manifest makes evident.

    Only `false` is ever suggested, because only `false` can take a row out.
    """
    out: dict[str, tuple[bool, str]] = {}
    inventory = manifest.agent_inventory
    models = [m for a in inventory.agents for m in a.models] if inventory else []
    if (
        models
        and all(m.hosting == "third_party_api" for m in models)
        and not (manifest.training_data_description or "").strip()
    ):
        out["trains_models"] = (
            False,
            "every model in the agent inventory is declared as a third-party API "
            "and the manifest describes no training data.",
        )
    return out


def suggest_scope(fw: str, manifest: SystemManifest) -> list[ScopeSuggestion]:
    """Scope answers for `fw` that the manifest makes evident and the person has
    not answered, each with the rows it would take out. A suggestion that would
    take nothing out in `fw` is left out. Empty for a derived pack."""
    pack = FRAMEWORKS.get(fw)
    requirements = pack_requirements(pack) if pack is not None else None
    if requirements is None:
        return []
    inputs = manifest.framework_inputs.get(fw, FrameworkInputs())
    current = inputs.scope.answers() if inputs.scope is not None else {}
    declared = declared_scope_keys(fw)
    already = set(_scope_exclusions(fw, requirements, inputs))
    found: list[ScopeSuggestion] = []
    for key, (answer, reason) in _evident_answers(manifest).items():
        if key in current or key not in declared:
            continue
        trial = inputs.model_copy(
            update={"scope": FrameworkScope.model_validate({**current, key: answer})}
        )
        rows = tuple(
            rid
            for rid in _scope_exclusions(fw, requirements, trial)
            if rid not in already
        )
        if rows:
            found.append(ScopeSuggestion(key, answer, reason, rows))
    return found


# Packs whose rows carry `iso_27001` / `soc2` anchors that name an equivalent
# control. Other packs link those frameworks only as related ground, which is
# too loose to prefill from.
PREFILL_PACKS = frozenset({"ISO_IEC_27090"})
# Row field -> pack that holds the control, whose row ids are "<pack>:<anchor>".
_ANCHORS = {"iso_27001": "ISO_IEC_27001", "soc2": "SOC_2"}


@dataclass(frozen=True)
class PrefillSuggestion:
    """A row whose mapped ISO 27001 / SOC 2 controls the customer already attested."""

    row: str
    sources: tuple[dict[str, str], ...]
    mapped: int

    def as_dict(self, fw: str) -> dict[str, Any]:
        return {
            "row": self.row,
            "prefill_from": [dict(s) for s in self.sources],
            "attested": len(self.sources),
            "mapped": self.mapped,
            "text": self.describe(fw),
        }

    def describe(self, fw: str) -> str:
        names = ", ".join(s["control"] for s in self.sources)
        return (
            f"{self.row}: prefill from {names} ({len(self.sources)} of "
            f"{self.mapped} mapped controls attested). Not applied: the row stays "
            f"Unverified until you confirm the control covers the AI-specific part "
            f"and record a {fw} attestation."
        )


def prefill_suggestions(
    fw: str, manifest: SystemManifest, today: date | None = None
) -> list[PrefillSuggestion]:
    """Rows of `fw` whose mapped ISO 27001 or SOC 2 controls carry a current
    attestation in the manifest's `framework_inputs`.

    Only attestations count (an expired one, `valid_until` before `today`, does
    not), never evidence found by a probe. A row that already has an attestation
    or an exclusion of its own is left out. Nothing here changes a status.
    """
    pack = FRAMEWORKS.get(fw)
    requirements = pack_requirements(pack) if pack is not None else None
    if fw not in PREFILL_PACKS or requirements is None:
        return []
    today = today or datetime.now(UTC).date()
    own = manifest.framework_inputs.get(fw, FrameworkInputs())
    held = {
        pack_key: {
            rid: a
            for rid, a in manifest.framework_inputs.get(
                pack_key, FrameworkInputs()
            ).attested.items()
            if a.valid_until is None or a.valid_until >= today
        }
        for pack_key in _ANCHORS.values()
    }
    found: list[PrefillSuggestion] = []
    for rid, config in requirements.items():
        if rid in own.attested or rid in own.excluded:
            continue
        mapped = 0
        sources: list[dict[str, str]] = []
        for field, pack_key in _ANCHORS.items():
            for anchor in config.get(field, []):
                mapped += 1
                control = f"{pack_key}:{anchor}"
                if (a := held[pack_key].get(control)) is not None:
                    sources.append(
                        {
                            "control": control,
                            "attested_by": a.attested_by,
                            "attested_at": a.attested_at,
                        }
                    )
        if sources:
            found.append(PrefillSuggestion(rid, tuple(sources), mapped))
    return found


def suggestions(
    fw: str, manifest: SystemManifest, today: date | None = None
) -> dict[str, list[dict[str, Any]]]:
    """Every suggestion for `fw` as plain data, keyed by kind; kinds with none are
    left out, so an empty dict means nothing to show."""
    found = {
        "scope": [s.as_dict(fw) for s in suggest_scope(fw, manifest)],
        "prefill": [p.as_dict(fw) for p in prefill_suggestions(fw, manifest, today)],
    }
    return {kind: rows for kind, rows in found.items() if rows}
