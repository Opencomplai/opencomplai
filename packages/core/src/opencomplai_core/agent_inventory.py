"""Declared agent inventory carried in the system manifest.

The inventory is a provider's own declaration of the agents, tools, models,
mandate, delegation, guardrails and logging of an agent system. This module
records it verbatim and checks that it is internally consistent; it never
generates or interprets compliance content (``responsibility_map`` is free
text written by the provider).

Two conventions here are design choices, not sourced from any standard:

* A tool reference in a mandate is the string ``tool:<name>``.
* A tool reference must name a tool declared by the *same* agent.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SerializerFunctionWrapHandler,
    field_validator,
    model_serializer,
    model_validator,
)

_Str = Annotated[str, Field(min_length=1)]
_TOOL_PREFIX = "tool:"


def _check_iso(value: str | None) -> str | None:
    if value is not None:
        try:
            datetime.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(f"not an ISO 8601 date or timestamp: {value!r}") from exc
    return value


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _OmitNew(_Strict):
    """A model whose 0.17 UK_AGENTIC fields (``_NEW``) are left out of a dump
    while unset, so a manifest without them serialises exactly as in 0.16."""

    _NEW: tuple[str, ...] = ()

    @model_serializer(mode="wrap")
    def _omit_unset_new(self, handler: SerializerFunctionWrapHandler) -> dict:
        data = handler(self)
        for name in self._NEW:
            if getattr(self, name) is None:
                data.pop(name, None)
        return data


# UK_AGENTIC (0.17.0) vocabularies. Literal on purpose: a typo is a manifest
# error (exit 2), not a silent pass (engineering review D-25).
ActionClass = Literal[
    "payment",
    "credit",
    "investment",
    "transfer",
    "promotion",
    "advice",
    "information",
    "other",
]
Autonomy = Literal["assistive", "supervised", "autonomous"]
# Where a model runs (0.17.0, optional on a model reference). A record of the
# provider's own declaration; no rule treats a value as a legal position.
ModelHosting = Literal["self_hosted", "private_cloud", "third_party_api"]


class AgentTool(_OmitNew):
    _NEW = ("action_class",)

    name: _Str
    kind: Literal["mcp", "function", "api"]
    scope: str | None = None
    side_effects: bool | None = None
    requires_approval: bool | None = None
    action_class: ActionClass | None = None


class AgentModelFallback(_Strict):
    """The model an agent falls back to (UKA-07); same shape as AgentModelRef."""

    provider: _Str
    model: _Str
    via: str | None = None


class AgentModelRef(_OmitNew):
    _NEW = ("fallback", "hosting")

    provider: _Str
    model: _Str
    via: str | None = None
    fallback: AgentModelFallback | None = None
    hosting: ModelHosting | None = None


class AgentMandate(_Strict):
    """What the agent may and may not do, as the provider declared it.

    An entry of the form ``tool:<name>`` in either action list must name a
    tool declared by the same agent (see :func:`check_inventory`).
    """

    permitted_actions: list[str] = Field(default_factory=list)
    prohibited_actions: list[str] = Field(default_factory=list)
    limits: dict[str, str | int | float | bool] = Field(default_factory=dict)
    granted_by: str | None = None
    granted_at: str | None = None
    expires_at: str | None = None
    review_cadence: str | None = None

    _iso = field_validator("granted_at", "expires_at")(_check_iso)


class AgentDelegation(_Strict):
    may_delegate_to: list[_Str] = Field(default_factory=list)
    max_depth: int | None = Field(None, ge=0)


class AgentGuardrail(_Strict):
    kind: _Str
    evidence_ref: str | None = None


class AgentLogging(_Strict):
    decision_log_ref: str | None = None
    captures_intent: bool | None = None


class AgentStopControl(_Strict):
    """How the agent is paused or stopped (UKA-04). ``mechanism`` stays a free
    string so an unknown value is a UKA-04 finding, not a load error (D-25)."""

    mechanism: _Str
    evidence_ref: str | None = None
    last_tested: str | None = None

    _iso = field_validator("last_tested")(_check_iso)


class AgentDisclosures(_Strict):
    """AI-interaction disclosures of a consumer-facing agent (UKA-05)."""

    ai_interaction: bool | None = None
    limits_of_advice: bool | None = None
    human_route: bool | None = None
    evidence_ref: str | None = None


_Role = Annotated[str, Field(max_length=120)]


class AgentAccountability(_Strict):
    """Role titles (never personal names) that own the agent (UKA-06)."""

    business_owner_role: _Role | None = None
    technical_owner_role: _Role | None = None
    deployer_accountable_role: _Role | None = None


class AgentSpec(_OmitNew):
    _NEW = (
        "autonomy",
        "consumer_facing",
        "stop_control",
        "disclosures",
        "accountability",
        "purpose",
        "data_scope",
        "human_checkpoints",
        "prompt_sha256",
        "prompt_ref",
    )

    id: _Str
    name: _Str
    parent_id: str | None = Field(None, min_length=1)
    tools: list[AgentTool] = Field(default_factory=list)
    models: list[AgentModelRef] = Field(default_factory=list)
    mandate: AgentMandate | None = None
    delegation: AgentDelegation | None = None
    guardrails: list[AgentGuardrail] = Field(default_factory=list)
    logging: AgentLogging | None = None
    # UK_AGENTIC (0.17.0): optional, omitted from a dump while unset.
    autonomy: Autonomy | None = None
    consumer_facing: bool | None = None
    stop_control: AgentStopControl | None = None
    disclosures: AgentDisclosures | None = None
    accountability: AgentAccountability | None = None
    # Autonomy register (optional, omitted from a dump while unset): what the
    # agent is for, the data it may touch and the points where a person steps in.
    purpose: Annotated[str, Field(min_length=1, max_length=500)] | None = None
    data_scope: list[_Str] | None = None
    human_checkpoints: list[_Str] | None = None
    # Prompt identity (optional, omitted from a dump while unset): the SHA-256 of
    # the agent's system prompt (lowercase hex) and where the prompt lives. The
    # prompt text is never stored; a reference is one line, so pasted text is refused.
    prompt_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")] | None = None
    prompt_ref: (
        Annotated[str, Field(max_length=300, pattern=r"^[^\r\n]*\S[^\r\n]*$")] | None
    ) = None

    @model_validator(mode="after")
    def _unique_tool_names(self) -> AgentSpec:
        names = [t.name for t in self.tools]
        dupes = sorted({n for n in names if names.count(n) > 1})
        if dupes:
            raise ValueError(f"agent {self.id!r}: duplicate tool name {dupes[0]!r}")
        return self


class ResponsibilityMap(_Strict):
    """Free-form provider declaration; recorded verbatim, never interpreted."""

    customer_obligations: list[str] = Field(default_factory=list)
    upstream_provider_obligations: list[str] = Field(default_factory=list)


class AgentInventory(_Strict):
    agents: list[AgentSpec] = Field(..., min_length=1)
    responsibility_map: ResponsibilityMap | None = None

    @model_validator(mode="after")
    def _unique_agent_ids(self) -> AgentInventory:
        ids = [a.id for a in self.agents]
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        if dupes:
            raise ValueError(f"duplicate agent id {dupes[0]!r}")
        return self


def check_inventory(inv: AgentInventory) -> list[str]:
    """Deep graph checks; returns sorted errors, each naming the agent id."""
    by_id = {a.id: a for a in inv.agents}
    errors: set[str] = set()

    # (a) dangling parents, (b) parent cycles. Every walk uses a visited set.
    cyclic: set[str] = set()  # agents whose parent chain loops
    for agent in inv.agents:
        if agent.parent_id is not None and agent.parent_id not in by_id:
            errors.add(f"agent {agent.id!r}: dangling parent {agent.parent_id!r}")
        seen: set[str] = set()
        cur: str | None = agent.id
        while cur is not None and cur in by_id:
            if cur in seen:
                cyclic.add(agent.id)
                errors.add(f"agent {cur!r}: parent cycle")
                break
            seen.add(cur)
            cur = by_id[cur].parent_id

    # (c) delegation: dangling delegates, and descendant depth vs max_depth.
    # Longest chain below each acyclic agent, found by walking up from each.
    height: dict[str, int] = {}
    for agent in inv.agents:
        if agent.id in cyclic:
            continue
        dist, cur = 0, agent.parent_id
        while cur is not None and cur in by_id:
            dist += 1
            height[cur] = max(height.get(cur, 0), dist)
            cur = by_id[cur].parent_id
    for agent in inv.agents:
        d = agent.delegation
        if d is None:
            continue
        for target in d.may_delegate_to:
            if target not in by_id:
                errors.add(f"agent {agent.id!r}: dangling delegate {target!r}")
        if (
            d.max_depth is not None
            and agent.id not in cyclic
            and height.get(agent.id, 0) > d.max_depth
        ):
            errors.add(
                f"agent {agent.id!r}: delegation depth {height[agent.id]} "
                f"exceeds max_depth {d.max_depth}"
            )

    # (d) tool refs in the mandate must name a tool of the same agent.
    for agent in inv.agents:
        if agent.mandate is None:
            continue
        known = {t.name for t in agent.tools}
        for action in (
            *agent.mandate.permitted_actions,
            *agent.mandate.prohibited_actions,
        ):
            if action.startswith(_TOOL_PREFIX):
                name = action[len(_TOOL_PREFIX) :]
                if name not in known:
                    errors.add(f"agent {agent.id!r}: unknown tool ref {name!r}")
    return sorted(errors)
