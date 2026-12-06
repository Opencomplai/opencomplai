"""Agentic autonomy register: one versioned entry per declared agent.

A projection of the manifest's ``agent_inventory`` (no new source of truth): who
owns the agent, what it is for, which tools, data and limits it has, where a
person steps in, how it is stopped, and which senior manager is accountable.
Roles are titles, never personal names. A declaration is not evidence that a
control works, so the register carries no verdict; ``not_declared`` lists the
fields a reader should still ask about.

Versioning needs no clock. Each entry has a ``digest`` of its content and a
``revision``: 1 when new, unchanged against a ``previous`` export when the digest
matches, otherwise the previous revision plus one.

Pure functions: no I/O, no clock.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from collections.abc import Iterable
from typing import Any

from opencomplai_core.agent_inventory import AgentSpec
from opencomplai_core.models import SystemManifest
from opencomplai_core.uk_agentic import shareable_inventory

REGISTER_SCHEMA = "opencomplai.agent-register/1"
NOTICE = (
    "Declared by the provider, not verified. Roles are titles, not names. "
    "Evidence only; not a compliance verdict."
)

CSV_COLUMNS = (
    "id",
    "name",
    "revision",
    "digest",
    "purpose",
    "autonomy",
    "business_owner_role",
    "technical_owner_role",
    "accountable_senior_manager_role",
    "tools",
    "data_scope",
    "limits",
    "approval_gated_tools",
    "declared_checkpoints",
    "route_to_person",
    "kill_switch_mechanism",
    "kill_switch_evidence",
    "kill_switch_last_tested",
    "not_declared",
    "system_role",
)

SYSTEM_ROLE_VALUES = ("provider", "deployer", "mixed", "unknown")


def system_role_from_roles(roles: Iterable[str] | None) -> str:
    """Classify operator roles the same way R-07 decides provider-only.

    ``system_role`` is derived from the operator roles you declared. It is not
    a legal determination of your role.

    ``unknown`` and empty values are ignored. No recognised role (including no
    linked system) is ``unknown``. ``provider`` without ``deployer`` or
    ``both`` is ``provider``; ``deployer`` without ``provider`` or ``both`` is
    ``deployer``; otherwise (``both``, or both provider and deployer) is
    ``mixed``.
    """
    recognised = {
        str(r).casefold()
        for r in (roles or [])
        if r
        and str(r).strip()
        and str(r).casefold() in {"provider", "deployer", "both"}
    }
    if not recognised:
        return "unknown"
    if "both" in recognised or ("provider" in recognised and "deployer" in recognised):
        return "mixed"
    if "provider" in recognised:
        return "provider"
    return "deployer"


def _manifest_roles(manifest: SystemManifest) -> list[str]:
    roles = list(manifest.operator_roles or [])
    if manifest.operator_role:
        roles.append(str(manifest.operator_role))
    return roles


def _published(entry: dict[str, Any], *, system_role: str) -> dict[str, Any]:
    """Additive 0.18.1 view: ``system_role`` is derived from the manifest and is
    never fed to ``_digest``."""
    out = dict(entry)
    out["system_role"] = system_role
    return out


def _entry(agent: AgentSpec) -> dict[str, Any]:
    acc = agent.accountability
    sc = agent.stop_control
    mandate = agent.mandate
    gated = sorted(t.name for t in agent.tools if t.requires_approval is True)
    declared = list(agent.human_checkpoints or [])
    entry: dict[str, Any] = {
        "id": agent.id,
        "name": agent.name,
        "purpose": agent.purpose,
        "autonomy": agent.autonomy,
        "owner": {
            "business_role": acc.business_owner_role if acc else None,
            "technical_role": acc.technical_owner_role if acc else None,
        },
        "accountable_senior_manager_role": (
            acc.deployer_accountable_role if acc else None
        ),
        "tools": [
            {
                "name": t.name,
                "kind": t.kind,
                "scope": t.scope,
                "side_effects": t.side_effects,
                "requires_approval": t.requires_approval,
                "action_class": t.action_class,
            }
            for t in agent.tools
        ],
        "data_scope": list(agent.data_scope or []),
        "limits": dict(sorted(mandate.limits.items())) if mandate else {},
        "human_checkpoints": {
            "approval_gated_tools": gated,
            "declared": declared,
            "route_to_person": agent.disclosures.human_route
            if agent.disclosures
            else None,
        },
        "kill_switch": (
            {
                "mechanism": sc.mechanism,
                "evidence_ref": sc.evidence_ref,
                "last_tested": sc.last_tested,
            }
            if sc
            else None
        ),
    }
    entry["not_declared"] = _not_declared(entry)
    return entry


def _blank(value: object) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _not_declared(e: dict[str, Any]) -> list[str]:
    owner = e["owner"]
    cp = e["human_checkpoints"]
    missing = {
        "purpose": _blank(e["purpose"]),
        "owner": _blank(owner["business_role"]) and _blank(owner["technical_role"]),
        "accountable_senior_manager": _blank(e["accountable_senior_manager_role"]),
        "tools": not e["tools"],
        "data_scope": not e["data_scope"],
        "limits": not e["limits"],
        "human_checkpoints": not cp["approval_gated_tools"] and not cp["declared"],
        "kill_switch": e["kill_switch"] is None,
    }
    return [name for name, gone in missing.items() if gone]


def _digest(entry: dict[str, Any]) -> str:
    body = json.dumps(entry, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]


def _previous_by_id(previous: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    if previous is None:
        return {}
    if previous.get("schema") != REGISTER_SCHEMA or not isinstance(
        previous.get("agents"), list
    ):
        raise ValueError(f"not an agent register export (expected {REGISTER_SCHEMA})")
    out: dict[str, dict[str, Any]] = {}
    for a in previous["agents"]:
        if not isinstance(a, dict) or not isinstance(a.get("id"), str):
            raise ValueError("previous register has an agent without an id")
        out[a["id"]] = a
    return out


def build_register(
    manifest: SystemManifest, previous: dict[str, Any] | None = None
) -> dict[str, Any]:
    """The register for this manifest; ``previous`` is an earlier export, used
    only to carry revisions forward. Raises ValueError for a previous file that
    is not a register export."""
    before = _previous_by_id(previous)
    inv = shareable_inventory(manifest)
    agents: list[dict[str, Any]] = []
    role = system_role_from_roles(_manifest_roles(manifest))
    for spec in inv.agents if inv else []:
        entry = _entry(spec)
        digest = _digest(entry)
        old = before.get(spec.id, {})
        old_rev = old.get("revision")
        if not isinstance(old_rev, int) or isinstance(old_rev, bool) or old_rev < 1:
            revision = 1
        elif old.get("digest") == digest:
            revision = old_rev
        else:
            revision = old_rev + 1
        agents.append(
            {
                **_published(entry, system_role=role),
                "revision": revision,
                "digest": digest,
            }
        )
    current = {a["id"] for a in agents}
    return {
        "schema": REGISTER_SCHEMA,
        "system_id": manifest.system_id,
        "notice": NOTICE,
        "agents": agents,
        "removed": sorted(set(before) - current),
    }


def _cell(value: object) -> str:
    text = "" if value is None else str(value)
    # A spreadsheet reads a leading = + - @ as a formula: quote it.
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def _row(a: dict[str, Any]) -> dict[str, Any]:
    cp = a["human_checkpoints"]
    ks = a["kill_switch"] or {}
    return {
        "id": a["id"],
        "name": a["name"],
        "revision": a["revision"],
        "digest": a["digest"],
        "purpose": a["purpose"],
        "autonomy": a["autonomy"],
        "business_owner_role": a["owner"]["business_role"],
        "technical_owner_role": a["owner"]["technical_role"],
        "accountable_senior_manager_role": a["accountable_senior_manager_role"],
        "tools": "; ".join(f"{t['name']} ({t['kind']})" for t in a["tools"]),
        "data_scope": "; ".join(a["data_scope"]),
        "limits": "; ".join(f"{k}={v}" for k, v in a["limits"].items()),
        "approval_gated_tools": "; ".join(cp["approval_gated_tools"]),
        "declared_checkpoints": "; ".join(cp["declared"]),
        "route_to_person": cp["route_to_person"],
        "kill_switch_mechanism": ks.get("mechanism"),
        "kill_switch_evidence": ks.get("evidence_ref"),
        "kill_switch_last_tested": ks.get("last_tested"),
        "not_declared": "; ".join(a["not_declared"]),
        "system_role": a.get("system_role") or "unknown",
    }


def register_csv(register: dict[str, Any]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(CSV_COLUMNS)
    for a in register["agents"]:
        row = _row(a)
        w.writerow([_cell(row[c]) for c in CSV_COLUMNS])
    return buf.getvalue()
