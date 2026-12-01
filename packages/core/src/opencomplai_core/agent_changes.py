"""Time-series evidence of agent changes (A016).

Each time the declared agent inventory differs from what the ledger last recorded,
one evidence entry per changed (agent, facet) is appended to a signed, hash-chained
ledger (``SigningDomain.AGENT_CHANGE_LOG``). Replaying the ledger up to a date gives
the declared control state of every agent on that date (``state_as_of``).

Facets: ``tools``, ``models``, ``permissions`` (the mandate's action lists, grant
and expiry), ``limits`` (the mandate's limits) and ``config`` (everything else the
inventory declares: delegation, guardrails, logging, autonomy, stop control, ...).
A prompt is not part of the declared inventory, so a prompt change is not seen here
until the inventory carries one.

Entries hold the declared values, so the ledger stays on the machine that wrote it.
Honest ceiling: it records what the manifest declared when ``record_changes`` ran,
not what ran in production, and a chain cannot show that newest entries were removed.

No clock, no network: callers pass ``ts``.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from opencomplai_core.agent_inventory import AgentInventory, AgentSpec
from opencomplai_core.signed_log import SignedLog, verify_log
from opencomplai_core.signing import SigningDomain, canonical_json_bytes

LEDGER_NAME = "agent-change-ledger.jsonl"
EVENT = "agent_change"
FACETS = ("tools", "models", "permissions", "limits", "config")
_PERMISSION_KEYS = (
    "permitted_actions",
    "prohibited_actions",
    "granted_by",
    "granted_at",
    "expires_at",
    "review_cadence",
)


def _canon(value: Any) -> Any:
    """Order-insensitive lists and keys, so a reshuffled manifest is not a change."""
    if isinstance(value, dict):
        return {k: _canon(v) for k, v in sorted(value.items())}
    if isinstance(value, list):
        items = [_canon(v) for v in value]
        return sorted(items, key=lambda v: canonical_json_bytes(v))
    return value


def facet_values(agent: AgentSpec) -> dict[str, Any]:
    data = agent.model_dump(mode="json")
    mandate = data.get("mandate")
    config = {k: v for k, v in data.items() if k not in ("tools", "models", "mandate")}
    return {
        "tools": _canon(data["tools"]),
        "models": _canon(data["models"]),
        "permissions": _canon({k: mandate.get(k) for k in _PERMISSION_KEYS})
        if mandate
        else None,
        "limits": _canon(mandate.get("limits", {})) if mandate else None,
        "config": _canon(config),
    }


def _sha(value: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical_json_bytes(value)).hexdigest()


State = dict[str, dict[str, Any]]  # agent id -> facet -> declared value


def current_state(inventory: AgentInventory | None) -> State:
    if inventory is None:
        return {}
    return {a.id: facet_values(a) for a in inventory.agents}


def _entries(ledger: Path) -> list[dict]:
    if not Path(ledger).is_file():
        return []
    if not verify_log(ledger, SigningDomain.AGENT_CHANGE_LOG).ok:
        raise ValueError(f"agent change ledger {ledger} does not verify")
    return SignedLog(Path(ledger), SigningDomain.AGENT_CHANGE_LOG).entries()


def _apply(state: State, payload: dict) -> None:
    agent, facet = payload["agent_id"], payload["facet"]
    if payload["kind"] == "removed":
        state.get(agent, {}).pop(facet, None)
        if agent in state and not state[agent]:
            del state[agent]
    else:
        state.setdefault(agent, {})[facet] = payload["value"]


def _replay(entries: list[dict], as_of: datetime | None = None) -> State:
    state: State = {}
    for e in entries:
        if as_of is not None and _utc(e["ts"]) > as_of:
            break  # ponytail: entries are appended in time order; out-of-order ts is not re-sorted
        if e["payload"].get("event") == EVENT:
            _apply(state, e["payload"])
    return state


def _utc(ts: str | datetime) -> datetime:
    dt = ts if isinstance(ts, datetime) else datetime.fromisoformat(ts)
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def diff(old: State, new: State) -> list[dict]:
    """Change payloads (without the event envelope) from ``old`` to ``new``."""
    out: list[dict] = []
    for agent in sorted(set(old) | set(new)):
        before, after = old.get(agent, {}), new.get(agent, {})
        for facet in FACETS:
            if facet in after and before.get(facet) != after[facet]:
                kind = "changed" if facet in before else "added"
                out.append(
                    {
                        "agent_id": agent,
                        "facet": facet,
                        "kind": kind,
                        "value": after[facet],
                        "value_sha256": _sha(after[facet]),
                    }
                )
            elif facet in before and facet not in after:
                out.append(
                    {
                        "agent_id": agent,
                        "facet": facet,
                        "kind": "removed",
                        "value": None,
                        "value_sha256": _sha(None),
                    }
                )
    return out


def record_changes(
    ledger: Path,
    system_id: str,
    inventory: AgentInventory | None,
    *,
    ts: str,
    private_pem: bytes | None = None,
) -> list[dict]:
    """Append one signed entry per change since the ledger's last state; ``[]`` if none.

    Raises ValueError when the existing ledger does not verify (nothing is appended)."""
    log = SignedLog(Path(ledger), SigningDomain.AGENT_CHANGE_LOG)
    changes = diff(_replay(_entries(ledger)), current_state(inventory))
    return [
        log.append(
            {"event": EVENT, "system_id": system_id, **c},
            ts=ts,
            private_pem=private_pem,
        )
        for c in changes
    ]


def state_as_of(ledger: Path, as_of: str | datetime) -> State:
    """The declared state of every agent at ``as_of`` (UTC; a naive time is UTC).

    Empty before the first entry. Raises ValueError for a ledger that does not verify."""
    return _replay(_entries(ledger), _utc(as_of))


def history(ledger: Path, agent_id: str | None = None) -> list[dict]:
    """Change entries in order, optionally of one agent."""
    return [
        e
        for e in _entries(ledger)
        if e["payload"].get("event") == EVENT
        and (agent_id is None or e["payload"]["agent_id"] == agent_id)
    ]
