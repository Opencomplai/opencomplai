"""
Tamper-evident, optionally signed log of an agent's decisions.

A thin SDK layer over the shared hash-chained ``SignedLog`` in ``opencomplai_core``.
Only metadata is stored: the raw tool input is never written, just its SHA-256.

Honest ceiling: a chain cannot detect removal of the newest entries. Store
``head()`` and ``len()`` elsewhere and pass them to ``verify`` as
``expected_head`` / ``expected_count`` to catch truncation. ``verify`` without a
public key checks chain integrity only, not signatures.
"""

from __future__ import annotations

import dataclasses
import hashlib
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from opencomplai_core.signed_log import LogVerification, SignedLog, verify_log
from opencomplai_core.signing import SigningDomain, canonical_json_bytes, resolve_key

_OUTCOMES = ("success", "failure", "blocked")
_MAX_INTENT = 1000
_FIELDS = {
    "agent_id": str,
    "mandate_ref": (str, type(None)),
    "intent": str,
    "tool": str,
    "input_hash": str,
    "outcome": str,
    "outside_mandate": bool,
}
# Optional since 0.17.0: written only when set, so older entries keep their bytes.
_OPTIONAL_FIELDS = {"approval_ref": str, "guardrail": dict}
_MAX_APPROVAL_REF = 128
_GUARDRAIL_VERDICTS = ("pass", "flagged", "blocked")
_GUARDRAIL_KEYS = {"mode", "verdict", "input_rules", "output_rules"}


def _check_guardrail(g: object) -> None:
    ok = (
        isinstance(g, dict)
        and set(g) == _GUARDRAIL_KEYS
        and g["mode"] in ("log", "block")
        and g["verdict"] in _GUARDRAIL_VERDICTS
        and all(
            isinstance(g[k], list) and all(isinstance(r, str) for r in g[k])
            for k in ("input_rules", "output_rules")
        )
    )
    if not ok:
        raise ValueError(
            "guardrail must be a dict with mode, verdict, input_rules and output_rules"
        )


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


class AgentDecisionLog:
    def __init__(
        self,
        path: str | Path,
        *,
        signing_key: Path | bytes | None = None,
        clock: Callable[[], str] | None = None,
    ) -> None:
        self._log = SignedLog(Path(path), SigningDomain.AGENT_LOG)
        self._signing_key = signing_key
        self._clock = clock or _utc_now_iso

    def record(
        self,
        *,
        agent_id: str,
        tool: str,
        intent: str,
        tool_input: object,
        outcome: str,
        mandate_ref: str | None = None,
        outside_mandate: bool = False,
        approval_ref: str | None = None,
        guardrail: dict | None = None,
    ) -> dict:
        """``approval_ref`` (0.17.0) is the opaque id of the human approval for
        this action (ticket, approval-token id or ``sha256:<hex>``); never a
        name or email. It is the only evidence UK_AGENTIC UKA-08 accepts;
        ``mandate_ref`` is authority to act, not an approval."""
        if not agent_id or not tool or not intent:
            raise ValueError("agent_id, tool and intent must be non-empty")
        if len(intent) > _MAX_INTENT:
            raise ValueError(f"intent must be at most {_MAX_INTENT} characters")
        if outcome not in _OUTCOMES:
            raise ValueError(f"outcome must be one of {', '.join(_OUTCOMES)}")
        if not isinstance(outside_mandate, bool):
            raise ValueError("outside_mandate must be a bool")
        if approval_ref is not None and (
            not isinstance(approval_ref, str)
            or not approval_ref.strip()
            or len(approval_ref) > _MAX_APPROVAL_REF
            or "@" in approval_ref
        ):
            raise ValueError(
                f"approval_ref must be an opaque id of 1 to {_MAX_APPROVAL_REF} "
                "characters, not an email address"
            )
        if guardrail is not None:
            _check_guardrail(guardrail)
        key = self._signing_key
        if isinstance(key, Path):
            key = resolve_key(
                key
            )  # raises SigningKeyError; never a silent unsigned entry
        digest = hashlib.sha256(canonical_json_bytes({"input": tool_input}))
        payload: dict[str, Any] = {
            "agent_id": agent_id,
            "mandate_ref": mandate_ref,
            "intent": intent,
            "tool": tool,
            "input_hash": "sha256:" + digest.hexdigest(),
            "outcome": outcome,
            "outside_mandate": outside_mandate,
        }
        if approval_ref is not None:
            payload["approval_ref"] = approval_ref
        if guardrail is not None:
            payload["guardrail"] = guardrail
        return _flatten(self._log.append(payload, ts=self._clock(), private_pem=key))

    def entries(self) -> list[dict]:
        return [_flatten(e) for e in self._log.entries()]

    def head(self) -> str:
        return self._log.head()

    def __len__(self) -> int:
        return len(self._log)

    def verify(
        self,
        *,
        public_key: Path | bytes | None = None,
        require_signed: bool = False,
        expected_head: str | None = None,
        expected_count: int | None = None,
    ) -> LogVerification:
        if isinstance(public_key, Path):
            public_key = public_key.read_bytes()
        result = verify_log(
            self._log.path,
            SigningDomain.AGENT_LOG,
            public_pem=public_key,
            require_signed=require_signed,
            expected_head=expected_head,
            expected_count=expected_count,
        )
        if not result.ok:
            return result
        for e in self._log.entries():
            p = e["payload"]
            known = {**_FIELDS, **_OPTIONAL_FIELDS}
            if not set(_FIELDS) <= set(p) <= set(known) or any(
                type(p[k]) not in (t if isinstance(t, tuple) else (t,))
                for k, t in known.items()
                if k in p
            ):
                return dataclasses.replace(
                    result, ok=False, error="schema", bad_seq=e["seq"]
                )
        return result


def _flatten(entry: dict) -> dict:
    out = {"seq": entry["seq"], "ts": entry["ts"], **entry["payload"]}
    out["prev_hash"] = entry["prev_hash"]
    out["hash"] = entry["hash"]
    if entry.get("signature"):
        out["signature"] = entry["signature"]
    return out
