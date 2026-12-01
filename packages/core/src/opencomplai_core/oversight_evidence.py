"""Human-oversight evidence records for AI actions (A028).

A record says: reviewer X looked at the logged AI action (an agent decision-log
entry, named by its hash) at time T and decided approved or rejected. Records are
entries of the signed oversight log (event ``action_reviewed``). Art. 14 rows built
from the manifest's agent declaration read PARTIAL at most; with complete records
for every logged run of an approval-gated tool they may read MET.

The AI cannot approve itself: a record is refused when the reviewer is the acting
agent or any agent of the declared inventory.

Design choices, not sourced from any standard (see ``OVERSIGHT_EVIDENCE_NOTE``):
in scope are the successful runs of tools declared ``requires_approval``; reviewer
identity is a declared string (a reviewer-held signing key would bind it harder);
the check is bound to the two log chains being intact.

No clock, no network. The only reads are the two log files.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from opencomplai_core.agent_inventory import AgentInventory
from opencomplai_core.agent_log_verify import decision_fields
from opencomplai_core.signed_log import SignedLog, verify_log
from opencomplai_core.signing import SigningDomain

RECORD_EVENT = "action_reviewed"
DECISIONS = ("approved", "rejected")
_REQUIRED = ("agent_id", "entry_hash", "action", "reviewer", "reviewed_at", "decision")

OVERSIGHT_EVIDENCE_NOTE = {
    "source": "design choice of this epic; no external citation (Regulation (EU) 2024/1689 Art. 14)",
    "confidence": "low",
    "needs_founder_review": True,
    "note": (
        "In scope: successful logged runs of approval-gated tools. A row reads MET only "
        "when every one has a valid review record and both log chains are intact; "
        "reviewer identity is a declared string, not a verified person."
    ),
}


def _norm(s: object) -> str:
    return str(s).strip().casefold().removeprefix("agent:")


def record_problem(
    payload: dict[str, Any],
    inventory: AgentInventory | None,
    actions: dict[str, dict],
) -> str | None:
    """Why a record does not count (a closed reason code), or None when it does.

    ``actions`` maps an agent-log entry hash to its decision fields."""
    if any(
        not isinstance(payload.get(k), str) or not payload[k].strip() for k in _REQUIRED
    ):
        return "missing_field"
    if payload["decision"] not in DECISIONS:
        return "bad_decision"
    try:
        datetime.fromisoformat(payload["reviewed_at"])
    except ValueError:
        return "bad_timestamp"
    act = actions.get(payload["entry_hash"])
    if (
        act is None
        or act["agent_id"] != payload["agent_id"]
        or _norm(act["tool"]).removeprefix("tool:")
        != _norm(payload["action"]).removeprefix("tool:")
    ):
        return "unknown_action"
    reviewer = _norm(payload["reviewer"])
    if reviewer == _norm(payload["agent_id"]):
        return "self_review"
    if inventory is not None and reviewer in {_norm(a.id) for a in inventory.agents}:
        return "reviewer_is_agent"
    return None


@dataclass(frozen=True)
class OversightCoverage:
    gated_actions: int  # successful logged runs of approval-gated tools
    reviewed: int  # of those, with at least one valid record
    records: int  # valid records
    invalid: tuple[str, ...]  # sorted distinct reason codes of refused records
    chains_ok: bool = True

    @property
    def complete(self) -> bool:
        return (
            self.chains_ok
            and self.gated_actions > 0
            and self.reviewed == self.gated_actions
        )


def gated_actions(entries: list[dict], inventory: AgentInventory) -> dict[str, dict]:
    """Entry hash -> decision fields, for successful runs of approval-gated tools."""
    gated = {
        a.id: {t.name.casefold() for t in a.tools if t.requires_approval is True}
        for a in inventory.agents
    }
    out: dict[str, dict] = {}
    for e in entries:
        f = decision_fields(e)
        tool = f["tool"] if isinstance(f["tool"], str) else ""
        if f["outcome"] == "success" and tool.casefold() in gated.get(
            f["agent_id"], ()
        ):
            out[e["hash"]] = f
    return out


def coverage(
    records: list[dict], agent_entries: list[dict], inventory: AgentInventory
) -> OversightCoverage:
    """``records`` are the payloads of ``action_reviewed`` oversight-log entries."""
    actions = gated_actions(agent_entries, inventory)
    reviewed: set[str] = set()
    invalid: set[str] = set()
    valid = 0
    for p in records:
        problem = record_problem(p, inventory, actions)
        if problem:
            invalid.add(problem)
        else:
            valid += 1
            reviewed.add(p["entry_hash"])
    return OversightCoverage(len(actions), len(reviewed), valid, tuple(sorted(invalid)))


def load_coverage(
    oversight_log: Path, agent_log: Path, inventory: AgentInventory | None
) -> OversightCoverage | None:
    """Coverage read from the two log files; None when there is no inventory or a log
    file is absent. A broken chain in either log gives ``chains_ok=False`` (never MET)."""
    if (
        inventory is None
        or not Path(oversight_log).is_file()
        or not Path(agent_log).is_file()
    ):
        return None
    ok = (
        verify_log(agent_log, SigningDomain.AGENT_LOG).ok
        and verify_log(oversight_log, SigningDomain.OVERSIGHT_LOG).ok
    )
    if not ok:
        return OversightCoverage(0, 0, 0, (), chains_ok=False)
    agent_entries = SignedLog(Path(agent_log), SigningDomain.AGENT_LOG).entries()
    records = [
        e["payload"]
        for e in SignedLog(Path(oversight_log), SigningDomain.OVERSIGHT_LOG).entries()
        if e["payload"].get("event") == RECORD_EVENT
    ]
    return coverage(records, agent_entries, inventory)
