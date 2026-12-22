"""
Shared Pydantic v2 models for Opencomplai.

This module is the single source of truth for all data contracts across
packages, services, and the CLI. Import from here — never redefine these
elsewhere.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime
from enum import StrEnum
from math import isfinite
from typing import Annotated, Any, Final, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    FiniteFloat,
    ModelWrapValidatorHandler,
    PrivateAttr,
    SerializationInfo,
    SerializerFunctionWrapHandler,
    TypeAdapter,
    ValidationError,
    field_validator,
    model_serializer,
    model_validator,
)

from opencomplai_core.agent_inventory import AgentInventory
from opencomplai_core.incident import IncidentContact
from opencomplai_core.serialization import (
    OMIT_DEFAULT,
    OMIT_EMPTY,
    OMIT_NONE,
    omit_by_table,
)
from opencomplai_core.summaries import ArtifactSummaries

# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class RiskLevel(StrEnum):
    """EU AI Act risk classification levels."""

    UNACCEPTABLE = "unacceptable"
    HIGH = "high"
    LIMITED = "limited"
    MINIMAL = "minimal"


class ScanResult(StrEnum):
    """Terminal states for a compliance scan."""

    PASS = "pass"
    CONTROL_FAIL = "control_fail"
    VALIDATION_FAIL = "validation_fail"
    POLICY_BLOCK = "policy_block"
    TRAP_DETECTED = "trap_detected"
    DEGRADED_COMPLETE = "degraded_complete"


class VerificationOutcome(StrEnum):
    """Outcome of a ground-truth verification task."""

    VERIFIED = "verified"
    ALERTED = "alerted"
    PENDING = "pending"


class AlertSeverity(StrEnum):
    """Severity level for bias and verification alerts."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class OverrideDecision(StrEnum):
    """HITL override decision."""

    APPROVED = "approved"
    REJECTED = "rejected"


class SystemState(StrEnum):
    """Deployment state machine states (PRD Section 8.2)."""

    RUNNING = "running"
    HALTED_PENDING_REVIEW = "halted_pending_review"
    INCIDENT_MODE = "incident_mode"


class ComplianceTarget(StrEnum):
    """Compliance framework a system is assessed against (D-3c).

    `EU_AI_ACT` is evaluated: `opencomplai gaps`/`check` compute a
    deterministic per-article verdict for it. `NIST_AI_RMF` is evaluated by
    re-projecting that same EU AI Act evidence through
    `data/framework_crosswalk.json` into per-subcategory NIST AI RMF 1.0
    verdicts (`nist_rmf_report.py`). Coverage is partial: a subcategory with
    no crosswalk row stays Unverified, never guessed. ISO/IEC 42001:2023 has
    no member here, because a new member would change the published dossier
    schema: it is the `ISO_IEC_42001` native framework pack in
    `frameworks.py`, attestation-led (partial, unreviewed), selected through
    `compliance_targets` or `--target ISO_IEC_42001`. Its per-article clause
    citation (`control_catalog`, the Mapped column of `opencomplai gaps`)
    stays a reference, not a verdict. Nothing here certifies ISO/IEC 42001
    conformity.
    """

    EU_AI_ACT = "EU_AI_ACT"
    NIST_AI_RMF = "NIST_AI_RMF"


class RmfFunction(StrEnum):
    """NIST AI RMF 1.0 core function (Table 1-4 of NIST AI 100-1)."""

    GOVERN = "GOVERN"
    MAP = "MAP"
    MEASURE = "MEASURE"
    MANAGE = "MANAGE"


# ---------------------------------------------------------------------------
# Core assessment models (used by packages/core engine, CLI, SDK)
# ---------------------------------------------------------------------------


class ModelMetadata(BaseModel):
    """Metadata describing the AI model being assessed."""

    name: str = Field(..., description="Human-readable model name")
    version: str = Field(..., description="Model version identifier")
    modality: str = Field(..., description="e.g. text, image, multimodal")
    use_case: str = Field(
        ...,
        max_length=2000,
        description="Primary intended use case",
    )
    deployment_context: str = Field(
        ..., description="e.g. production, research, internal"
    )


class AssessmentInput(BaseModel):
    """Input to the risk assessment engine."""

    model: ModelMetadata
    answers: dict[str, Any] = Field(
        default_factory=dict,
        description="Rule-specific answers keyed by rule ID",
    )


class RuleResult(BaseModel):
    """Result for a single assessed rule."""

    rule_id: str
    rule_name: str
    passed: bool
    rationale: str
    reference: str = Field(..., description="EU AI Act article or clause reference")


class RiskResult(BaseModel):
    """Output of the risk assessment engine."""

    model_name: str
    model_version: str
    risk_level: RiskLevel
    rules_evaluated: int
    rules_passed: int
    rules_failed: int
    rule_results: list[RuleResult]
    evidence_summary: str
    generated_at: str = Field(..., description="ISO 8601 timestamp")


# ---------------------------------------------------------------------------
# PRD entity models (used by services and CLI for the full workflow)
# ---------------------------------------------------------------------------

_NonEmptyStr = Annotated[str, Field(min_length=1)]


class AttestationEvidence(BaseModel):
    """Where the evidence behind an attestation lives: a pointer, never the content."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["link", "file", "record"]
    ref: _NonEmptyStr = Field(..., description="URL, path or record id")
    sha256: str | None = Field(
        None,
        pattern=r"^[0-9a-f]{64}$",
        description="SHA-256 of the referenced file, when there is one",
    )

    @model_serializer(mode="wrap")
    def _omit_unset_sha256(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, Any]:
        return omit_by_table(self, handler(self), {"sha256": OMIT_NONE})


# Add a row here to omit a new optional field when it is unset.
_ATTESTATION_OMIT = {
    "valid_until": OMIT_NONE,
    "evidence": OMIT_EMPTY,
    "record_id": OMIT_NONE,
}


class Attestation(BaseModel):
    """A provider's recorded statement that a framework requirement is met.

    Recorded verbatim from the manifest or from an attestation bundle; the engine
    never fabricates one. `valid_until`, `evidence` and `record_id` are optional,
    and an attestation that uses none of them serialises as it always did.
    """

    model_config = ConfigDict(extra="forbid")

    statement: _NonEmptyStr
    attested_by: _NonEmptyStr
    attested_at: _NonEmptyStr = Field(..., description="ISO 8601 date or timestamp")
    valid_until: date | None = Field(
        None,
        description=(
            "Last day the attestation counts. From the next day the row reads "
            "Unverified until it is renewed. Without it the attestation does not expire."
        ),
    )
    evidence: list[AttestationEvidence] = Field(
        default_factory=list,
        description="Pointers to the evidence behind the statement",
    )
    record_id: str | None = Field(
        None,
        pattern=r"^[A-Za-z0-9_.:-]{1,128}$",
        description=(
            "Id of the record in an attestation bundle. A bundle merge sets it; a "
            "manifest may carry it but nothing requires it."
        ),
    )

    @model_serializer(mode="wrap")
    def _omit_unset_fields(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, Any]:
        # An attestation that never used the newer fields serialises as before.
        return omit_by_table(self, handler(self), _ATTESTATION_OMIT)


# Bundle fields are bounded strings, so a closed schema can carry them: no
# free text.
BundleTimestamp = Annotated[
    str,
    Field(
        max_length=40,
        pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:.]+(Z|[+-][0-9]{2}:[0-9]{2})$",
        description="ISO 8601 timestamp with a UTC offset",
    ),
]
BundleSignature = Annotated[
    str,
    Field(
        max_length=256,
        pattern=r"^[A-Za-z0-9+/]+={0,2}$",
        description="Base64 Ed25519 signature",
    ),
]
BundleKeyId = Annotated[
    str,
    Field(
        max_length=64,
        pattern=r"^[A-Za-z0-9_.:-]{1,64}$",
        description="Id of the signing key",
    ),
]


class AttestationBundleRef(BaseModel):
    """The attestation bundle a scan was run with: its hash and signature, copied
    unchanged from the bundle. The bundle itself never enters the artifact."""

    model_config = ConfigDict(extra="forbid")

    sha256: str = Field(..., pattern=r"^[0-9a-f]{64}$")
    signature: BundleSignature
    key_id: BundleKeyId
    issued_at: BundleTimestamp
    count: int = Field(..., ge=0, le=1_000_000, description="Records in the bundle")


class AttestationBundleUnavailable(BaseModel):
    """A bundle was asked for and could not be used."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["unavailable"]
    reason: str = Field(
        ...,
        pattern=r"^[a-z0-9_]{1,64}$",
        description="Short machine code, for example fetch_failed",
    )


class ImportedFieldEvidence(BaseModel):
    """Where an imported manifest value came from. Provider-declared, not verified."""

    model_config = ConfigDict(extra="forbid")

    source: _NonEmptyStr
    status: Literal["attested"]
    source_file: _NonEmptyStr = Field(..., description="Basename only, never a path")
    card_sha256: _NonEmptyStr
    imported_on: _NonEmptyStr = Field(..., description="ISO 8601 date")


class ImportedPackEvidence(BaseModel):
    """A provider's deployer pack the deployer received and checked.

    Provenance only: nothing in `check` or `gaps` reads it.
    """

    model_config = ConfigDict(extra="forbid")

    source: Literal["deployer_pack"]
    status: Literal["imported_pack"]
    source_file: _NonEmptyStr = Field(..., description="Basename only, never a path")
    pack_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    provider_system_id: _NonEmptyStr
    verification: Literal["verified", "unsigned"]
    signer_key_id: Annotated[str, Field(pattern=r"^[0-9a-f]{16}$")] | None = None
    imported_on: _NonEmptyStr = Field(..., description="ISO 8601 date")


class FrameworkScope(BaseModel):
    """Yes/no answers about the system that take framework rows out of scope.

    None means not answered; only an answer of False can take a row out.
    """

    model_config = ConfigDict(extra="allow")

    trains_models: bool | None = Field(
        default=None, description="The system trains or fine-tunes models"
    )
    uses_retrieval: bool | None = Field(
        default=None, description="The system retrieves external content for the model"
    )
    public_api: bool | None = Field(
        default=None, description="The model is reachable through a public API"
    )

    @model_validator(mode="after")
    def _extras_are_answers(self) -> FrameworkScope:
        for key, value in (self.model_extra or {}).items():
            if value is not None and not isinstance(value, bool):
                raise ValueError(f"scope answer {key!r} must be true, false or null")
        return self

    def answer(self, key: str) -> bool | None:
        """The answer for `key`, or None when it is not answered."""
        value = getattr(self, key, None)
        return value if isinstance(value, bool) else None

    def answers(self) -> dict[str, bool]:
        """Every answered key (declared fields and extras) with its answer."""
        keys = [*type(self).model_fields, *(self.model_extra or {})]
        return {k: v for k in keys if (v := self.answer(k)) is not None}

    @model_serializer(mode="wrap")
    def _omit_unanswered(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, Any]:
        data = handler(self)
        return {k: v for k, v in data.items() if v is not None}


class FrameworkInputs(BaseModel):
    """Per-framework compliance declarations carried in the manifest.

    Keys are requirement ids as the framework spells them (e.g.
    "NIST_AI_RMF:GOVERN 1.1").
    """

    model_config = ConfigDict(extra="forbid")

    excluded: dict[_NonEmptyStr, _NonEmptyStr] = Field(
        default_factory=dict,
        description="Requirement id -> reason the requirement does not apply",
    )
    attested: dict[_NonEmptyStr, Attestation] = Field(
        default_factory=dict,
        description="Requirement id -> provider attestation that it is met",
    )
    scope: FrameworkScope | None = Field(
        default=None,
        description=(
            "Answers about the system that take rows out of scope. Left out of "
            "the serialised manifest when unset."
        ),
    )

    @model_serializer(mode="wrap")
    def _omit_unset_scope(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, Any]:
        # A manifest that never used `scope` serialises to the same bytes as before.
        return omit_by_table(self, handler(self), {"scope": OMIT_NONE})


class RecordKeeping(BaseModel):
    """Declared Art. 12 record-keeping posture (the declarable half only).

    Mirrors the declarable fields of `dossier.ArticleTwelveRecordKeeping`; the
    ledger root hash is measured, never declared, so it is not here.
    """

    model_config = ConfigDict(extra="forbid")

    logging_enabled: bool = False
    log_retention_days: int | None = Field(None, gt=0)
    evidence_vault_enabled: bool = False


class OversightRole(BaseModel):
    """One person or team that oversees the system (Art. 14), as declared."""

    model_config = ConfigDict(extra="forbid")

    role: _NonEmptyStr
    authority: str | None = Field(None, description="What this role may decide.")
    can_intervene: bool = False
    conditions: list[str] = Field(
        default_factory=list, description="When this role must act or stop the system."
    )
    training_ref: str | None = Field(
        None, description="Pointer to training evidence; never opened or verified."
    )


class HumanOversight(BaseModel):
    """Declared human-oversight arrangement; a statement, never verified."""

    model_config = ConfigDict(extra="forbid")

    roles: list[OversightRole] = Field(..., min_length=1)
    escalation: str | None = None
    evidence_refs: list[str] = Field(
        default_factory=list, description="Paths or URLs; never opened or checked."
    )

    @model_validator(mode="after")
    def _no_duplicate_roles(self) -> HumanOversight:
        seen: set[str] = set()
        for item in self.roles:
            key = item.role.strip().casefold()
            if key in seen:
                raise ValueError(f"duplicate oversight role: {item.role!r}")
            seen.add(key)
        return self


# Add a row here to omit a new optional field when it is unset.
_MANIFEST_OMIT = {
    "compliance_targets": OMIT_NONE,
    "framework_inputs": OMIT_EMPTY,
    "operator_roles": OMIT_EMPTY,
    "organisation_size": OMIT_NONE,
    "record_keeping": OMIT_NONE,
    "agent_inventory": OMIT_NONE,
    "human_oversight": OMIT_NONE,
    "incident_contacts": OMIT_EMPTY,
    "provider_contact": OMIT_NONE,
    "foreseeable_misuse": OMIT_EMPTY,
    "input_data_specifications": OMIT_NONE,
    "predetermined_changes": OMIT_EMPTY,
    "expected_lifetime_and_maintenance": OMIT_NONE,
    "log_interpretation": OMIT_NONE,
    "imported_evidence": OMIT_EMPTY,
}


def unknown_manifest_keys(raw: Mapping[str, Any]) -> list[str]:
    """Sorted top-level keys of a manifest dict that `SystemManifest` does not
    define (pydantic silently drops them, so a typo would otherwise vanish)."""
    return sorted(k for k in raw if k not in SystemManifest.model_fields)


# Compliance ruling (T42c): exact wording.
UK_AGENTIC_WAIVER_ERROR = (
    "UK_AGENTIC rows can't be excluded in the beta; UK waivers are planned for GA."
)


class SystemManifest(BaseModel):
    """
    System-of-record description of an AI system under compliance assessment.
    Created by `opencomplai init` and consumed by `opencomplai check`.
    """

    system_id: str = Field(..., description="Unique system identifier")
    intended_purpose: str = Field(
        ...,
        description="Primary intended purpose (maps to Annex III categories)",
    )
    compliance_target: ComplianceTarget = Field(
        ComplianceTarget.EU_AI_ACT, description="Compliance framework target"
    )
    compliance_targets: list[str] | None = Field(
        None,
        min_length=1,
        description=(
            "Frameworks to assess side by side, as framework registry keys "
            "(e.g. ['EU_AI_ACT', 'NIST_AI_RMF']). When set it takes precedence "
            "over compliance_target. Left out of the serialised manifest when unset."
        ),
    )
    framework_inputs: dict[str, FrameworkInputs] = Field(
        default_factory=dict,
        description=(
            "Exclusions and attestations per framework, keyed by framework "
            "registry key. Left out of the serialised manifest when empty."
        ),
    )

    @field_validator("framework_inputs")
    @classmethod
    def _no_uk_agentic_waivers(
        cls, value: dict[str, FrameworkInputs]
    ) -> dict[str, FrameworkInputs]:
        # 0.17 beta: the UK_AGENTIC pack has no waivers (Compliance v0.2). Only
        # this key is checked; `excluded` for every other framework is unchanged.
        uk = value.get("UK_AGENTIC")
        if uk is not None and uk.excluded:
            raise ValueError(UK_AGENTIC_WAIVER_ERROR)
        return value

    high_risk_presumption: bool = Field(
        False,
        description="True if the provider presumes the system is high-risk pending classification",
    )
    commit_ref: str = Field(
        "HEAD", description="Git commit reference for this assessment"
    )

    # Optional Annex IV Section 2 inputs. Stubbed defaults are acceptable at
    # MINIMAL risk; HIGH-risk providers must override these to avoid producing
    # a dossier that misrepresents the system to an auditor.
    training_data_description: str | None = Field(
        None,
        description=(
            "Free-text summary of training data sources, provenance and curation. "
            "Required for Annex IV Section 2 in HIGH-risk dossiers."
        ),
    )
    model_architecture: str | None = Field(
        None,
        description=(
            "Free-text description of the model architecture and core design. "
            "Required for Annex IV Section 2 in HIGH-risk dossiers."
        ),
    )
    performance_metrics: dict[str, float] = Field(
        default_factory=dict,
        description="Named numerical performance metrics for Annex IV Section 2.",
    )
    known_limitations: list[str] = Field(
        default_factory=list,
        description="Known limitations and failure modes for Annex IV Section 2.",
    )

    # Optional Annex IV Section 3 inputs (human oversight, monitoring, incident
    # response). Same compliance-liability reasoning as Section 2: stubbed
    # defaults are fine at MINIMAL risk; HIGH-risk providers must fill these.
    human_oversight_measures: list[str] = Field(
        default_factory=list,
        description="Concrete human-in-the-loop controls (Annex IV Section 3).",
    )
    monitoring_approach: str | None = Field(
        None,
        description="How the system is monitored in production (Annex IV Section 3).",
    )
    incident_response_procedure: str | None = Field(
        None,
        description="Pointer or description of incident-response procedure (Annex IV Section 3).",
    )

    # Optional Annex IV Sections 4, 6-9 provider attestations. These are
    # facts only the provider can supply — the engine records them verbatim
    # and never fabricates them. Absent, the corresponding dossier section
    # stays an explicit placeholder rather than a silently-omitted point;
    # for a HIGH-risk system that keeps `annex_iv_complete` False.
    metrics_appropriateness_rationale: str | None = Field(
        None,
        description=(
            "Free-text rationale for why the reported performance metrics are "
            "appropriate to the system's intended purpose. "
            "Required for Annex IV Section 4 in HIGH-risk dossiers."
        ),
    )
    lifecycle_changes: list[str] = Field(
        default_factory=list,
        description=(
            "Relevant changes made to the system through its lifecycle. "
            "Required for Annex IV Section 6 in HIGH-risk dossiers."
        ),
    )
    change_log_reference: str | None = Field(
        None,
        description=(
            "Pointer to the change log documenting the system's lifecycle changes. "
            "Required for Annex IV Section 6 in HIGH-risk dossiers."
        ),
    )
    harmonised_standards: list[str] = Field(
        default_factory=list,
        description=(
            "Harmonised standards applied in full or in part (Art. 40). "
            "Required for Annex IV Section 7 in HIGH-risk dossiers."
        ),
    )
    alternative_solutions: str | None = Field(
        None,
        description=(
            "Description of the solutions adopted to meet the requirements where "
            "no harmonised standards were applied. "
            "Required for Annex IV Section 7 in HIGH-risk dossiers."
        ),
    )
    eu_declaration_of_conformity_ref: str | None = Field(
        None,
        description=(
            "Reference to the EU declaration of conformity (Art. 47). "
            "Required for Annex IV Section 8 in HIGH-risk dossiers."
        ),
    )
    eu_declaration_of_conformity_sha256: str | None = Field(
        None,
        description=(
            "SHA-256 of the signed EU declaration of conformity as uploaded "
            "to the evidence vault (Art. 47). Lets a verifier confirm the "
            "referenced document matches this dossier without embedding the "
            "document itself. Annex IV Section 8."
        ),
    )
    post_market_monitoring_plan_ref: str | None = Field(
        None,
        description=(
            "Pointer to the post-market monitoring plan (Art. 72). "
            "Required for Annex IV Section 9 in HIGH-risk dossiers."
        ),
    )
    post_market_monitoring_summary: str | None = Field(
        None,
        description=(
            "Free-text summary of the post-market monitoring plan. "
            "Required for Annex IV Section 9 in HIGH-risk dossiers."
        ),
    )

    operator_role: str | None = Field(
        None,
        description="EU AI Act operator role from compliance checker (provider, deployer, etc.).",
    )
    checker_session: CheckerSessionRef | None = Field(
        None,
        description="Reference to the EU AI Act applicability checker session, if run.",
    )
    operator_roles: list[str] = Field(
        default_factory=list,
        description=(
            "Every operator role the checker found; `operator_role` stays the "
            "primary and is always written. Omitted when empty."
        ),
    )
    organisation_size: Literal["micro", "small", "medium", "large"] | None = Field(
        None,
        description="Organisation size class; nothing computes from it yet.",
    )
    record_keeping: RecordKeeping | None = Field(
        None, description="Declared Art. 12 record-keeping posture, if any."
    )
    agent_inventory: AgentInventory | None = Field(
        None,
        description="Declared agent inventory (agents, tools, mandate, delegation); omitted when absent.",
    )
    human_oversight: HumanOversight | None = Field(
        None,
        description="Structured human-oversight declaration (Art. 14); omitted when absent.",
    )
    incident_contacts: list[IncidentContact] = Field(
        default_factory=list,
        description="Who to notify for an incident (authority, deployer, ...); omitted when empty.",
    )
    provider_contact: str | None = Field(
        None,
        description="Provider identity and contact details (Art. 13(3)(a)); omitted when unset.",
    )
    foreseeable_misuse: list[str] = Field(
        default_factory=list,
        description="Known or foreseeable circumstances, including misuse, that may lead to risk (Art. 13(3)(b)(iii)); omitted when empty.",
    )
    input_data_specifications: str | None = Field(
        None,
        description="Specifications for the input data (Art. 13(3)(b)(vi)); omitted when unset.",
    )
    predetermined_changes: list[str] = Field(
        default_factory=list,
        description="Changes to the system and its performance pre-determined at the initial conformity assessment (Art. 13(3)(c)); omitted when empty.",
    )
    expected_lifetime_and_maintenance: str | None = Field(
        None,
        description="Expected lifetime and necessary maintenance and care measures (Art. 13(3)(e)); omitted when unset.",
    )
    log_interpretation: str | None = Field(
        None,
        description="How to collect, store and interpret the logs (Art. 13(3)(f)); omitted when unset.",
    )
    imported_evidence: dict[
        str,
        Annotated[
            ImportedFieldEvidence | ImportedPackEvidence, Field(discriminator="status")
        ],
    ] = Field(
        default_factory=dict,
        description="Manifest field -> provenance of a value imported from a model card, or `deployer_pack:<id>` -> a received provider pack; omitted when empty.",
    )

    @model_serializer(mode="wrap")
    def _omit_unset_framework_fields(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, Any]:
        # A manifest that never used the multi-framework fields must serialise
        # to the same bytes as before they existed.
        return omit_by_table(self, handler(self), _MANIFEST_OMIT)


#: Checker answer ids for the Art. 6(3)(a)-(d) exceptions, in the order the
#: grounds are stored and signed.
ART_6_3_GROUND_IDS = (
    "hr3_art_6_3",
    "hr4_narrow_task",
    "hr5_no_significant_risk",
    "hr6_accessory",
)

# Add a row here to omit a new optional field when it is unset.
_CHECKER_REF_OMIT = {
    "obligation_ids": OMIT_EMPTY,
    "rationale": OMIT_EMPTY,
    "derogation_grounds": OMIT_EMPTY,
}


class CheckerSessionRef(BaseModel):
    """Embedded reference to a completed checker run."""

    checker_version: str = Field(
        ..., description="Checker catalog version, e.g. checker-2025-07-28"
    )
    session_id: str = Field(..., description="UUID for this checker session")
    completed_at: str = Field(
        ..., description="ISO 8601 timestamp when checker completed"
    )
    report_json_path: str = Field(
        default="",
        description="Optional path to exported checker JSON report",
    )
    verdict: str | None = Field(
        default=None,
        description=(
            "Checker tier label, e.g. prohibited_practice or high_risk_ai_system. "
            "`check` fails a prohibited or high-risk verdict."
        ),
    )
    obligation_ids: list[str] = Field(
        default_factory=list,
        description="Obligation ids the checker session found applicable.",
    )
    rationale: list[str] = Field(
        default_factory=list,
        description="Why each role or obligation applies.",
    )
    derogation_grounds: list[str] = Field(
        default_factory=list,
        description=(
            "Art. 6(3) exception answers (hr3 to hr6) the run relied on to find an "
            "Annex III system not high-risk; omitted when none."
        ),
    )

    @model_serializer(mode="wrap")
    def _omit_unset_fields(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, Any]:
        return omit_by_table(self, handler(self), _CHECKER_REF_OMIT)


class ScanRequest(BaseModel):
    """Input to the compliance check workflow."""

    install_id: str = Field(..., description="UUID identifying the install instance")
    system_id: str
    commit_ref: str
    artifact_ref: str = Field(
        ..., description="Image tag, model artifact, or commit hash"
    )
    trigger: str = Field(..., description="install | ci_commit | manual_check")
    scan_mode: str = Field(..., description="ci | local | airgap")
    policy_bundle_version: str | None = None


# Add a row here to omit a new optional field when it is unset.
_ARTIFACT_OMIT = {
    "framework_reports": OMIT_NONE,
    "rule_set_version": OMIT_NONE,
    "cli_version": OMIT_NONE,
    "schema_version": OMIT_NONE,
    "manifest_sha256": OMIT_NONE,
    "timestamp": OMIT_NONE,
    "policy_bundle_version": OMIT_NONE,
    "tree_sha256": OMIT_NONE,
    "tree_dirty": OMIT_NONE,
    "summaries": OMIT_NONE,
    "attestation_bundle": OMIT_NONE,
    "gates": OMIT_NONE,
}


class GateResult(BaseModel):
    """One gated framework's outcome in a `check` run (UK_AGENTIC, 0.17.0).

    `failed_controls` is this framework's subset of the artifact's
    `failed_controls`; `waived_controls` are its manifest exclusions. Pipelines
    read it for one badge per gated framework; `result` is unchanged."""

    model_config = ConfigDict(extra="forbid")

    framework: str
    gated: bool = True
    passed: bool
    fail_on: Literal["missing", "partial", "unverified"]
    failed_controls: list[str] = Field(default_factory=list)
    waived_controls: list[str] = Field(default_factory=list)


class ScanStatusArtifact(BaseModel):
    """
    Machine-readable signed status artifact produced at the end of every scan.
    This is the canonical output consumed by CI gates and the premium dashboard.
    """

    install_id: str
    system_id: str
    commit_ref: str
    result: ScanResult
    failed_controls: list[str] = Field(default_factory=list)
    evidence_hashes: list[str] = Field(
        default_factory=list, description="SHA-256 hashes of evidence objects"
    )
    rationale_hash: str = Field(..., description="SHA-256 of the assessment rationale")
    duration_ms: int
    pending_verifications_count: int = 0
    signature: str | None = Field(
        None, description="Base64-encoded signature; None in unsigned OSS mode"
    )
    eval_summary: EvalSummary | None = Field(
        None, description="Pipeline evaluator outcomes when a sample set was supplied"
    )
    scan_summary: ScanSummary | None = Field(
        None, description="Code corroboration scan outcomes when --scan was used"
    )
    gap_report: GapReport | None = Field(
        None, description="Per-article gap status when --with-gaps was used"
    )
    nist_rmf_report: NistRmfReport | None = Field(
        None,
        description=(
            "Per-subcategory NIST AI RMF re-projection (CP-16) — present only "
            "when --with-gaps was used and NIST_AI_RMF is one of the resolved "
            "targets; None otherwise (including OSS/EU_AI_ACT mode)"
        ),
    )
    controls: ControlsSummary | None = Field(
        None,
        description=(
            "Control register summary (D9) — present when --with-gaps was "
            "used, with or without a vault; None without --with-gaps or when "
            "a configured vault sync failed"
        ),
    )
    framework_reports: dict[str, FrameworkReport] | None = Field(
        None,
        description=(
            "One FrameworkReport per target framework, in target order — present "
            "only when --with-gaps assessed a target set other than exactly "
            "EU_AI_ACT or exactly NIST_AI_RMF; omitted from the JSON otherwise"
        ),
    )
    # Provenance stamps; omitted while None so legacy bytes and signatures hold.
    rule_set_version: str | None = None
    cli_version: str | None = None
    schema_version: str | None = None
    manifest_sha256: str | None = None
    timestamp: str | None = None
    policy_bundle_version: str | None = None
    tree_sha256: str | None = Field(
        None,
        description=(
            "SHA-256 digest of the content of tracked plus untracked "
            "non-ignored files, stamped by `check` before signing; omitted "
            "outside a git repo"
        ),
    )
    tree_dirty: bool | None = Field(
        None,
        description=(
            "True for any tracked modification or any untracked non-ignored "
            "file when `check` ran; omitted outside a git repo"
        ),
    )
    summaries: ArtifactSummaries | None = Field(
        None, description="Closed leaf-only summaries block; omitted when None"
    )
    attestation_bundle: AttestationBundleRef | AttestationBundleUnavailable | None = (
        Field(
            None,
            description=(
                "The attestation bundle `check` was run with (hash and signature) "
                "or why none could be used; omitted when no bundle was configured"
            ),
        )
    )

    gates: list[GateResult] | None = Field(
        None,
        description=(
            "One entry per gated framework (--gate / opencomplai.yaml gate); "
            "omitted when nothing is gated"
        ),
    )

    @model_serializer(mode="wrap")
    def _omit_unset_framework_reports(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, Any]:
        # An artifact without framework reports must serialise, and so be
        # signed, byte-for-byte as it was before the field existed.
        return omit_by_table(self, handler(self), _ARTIFACT_OMIT)


class LedgerEvent(BaseModel):
    """
    A single event in the append-only hash-chained evidence ledger.
    Implemented in full in Phase 8 (Evidence Vault).
    """

    event_id: str = Field(..., description="UUID")
    ts: datetime
    event_type: str
    payload_hash: str = Field(..., description="SHA-256 of the event payload")
    prev_hash: str = Field(
        ..., description="SHA-256 of the previous event's canonical representation"
    )
    signer_id: str | None = Field(
        None, description="Identity of the human signer for HITL events"
    )


class EvidenceObject(BaseModel):
    """
    An immutable content-addressable evidence object stored in the local CAS.
    Implemented in full in Phase 8 (Evidence Vault).

    **Objects are stored as plaintext.** Integrity is enforced by re-hashing the
    stored bytes on read and comparing against the content hash; confidentiality
    is delegated to volume- or bucket-level encryption at the deployment layer.

    This model used to carry ``encryption_profile: str`` described as
    "AES-256-GCM | none". No CAS backend has ever encrypted anything, nothing
    ever set the field, and nothing ever read it — so the only thing it did was
    tell an auditor reading the schema (or the generated OpenAPI, where the
    description surfaced) that a control existed which did not. It has been
    removed rather than left to mislead. If encryption at rest is built later it
    will arrive as an explicit design — ciphertext storage needs a key-management
    decision this project has not made, and it changes what a "content hash"
    addresses — not by reinstating this field.

    Provenance and freshness metadata (``source``, ``source_version``,
    ``collected_at``, ``valid_until``) are optional. They were added after the
    original three fields, so pre-existing CAS objects and any producer or
    consumer that predates them remain valid with these fields absent (``None``).
    """

    evidence_id: str
    content_hash: str = Field(..., description="SHA-256; also the CAS storage key")
    storage_uri: str = Field(..., description="Local file path or URI")
    source: str | None = Field(
        None, description="Identity of the service or tool that collected this evidence"
    )
    source_version: str | None = Field(
        None, description="Version of the collecting service or detector, if known"
    )
    collected_at: str | None = Field(
        None, description="ISO-8601 timestamp when this evidence was collected"
    )
    valid_until: str | None = Field(
        None,
        description="ISO-8601 timestamp after which this evidence is considered stale",
    )


class VerificationTask(BaseModel):
    """
    A ground-truth verification task queued to Redis Streams.
    Implemented in full in Phase 10 (Risk Engine Enhancements).
    """

    task_id: str
    claim_ref: str
    source_ref: str
    request_hash: str = Field(
        ..., description="SHA-256 of the outbound adapter request"
    )
    response_hash: str | None = Field(
        None, description="SHA-256 of the adapter response; set on completion"
    )
    outcome: VerificationOutcome | None = None


class VerificationProof(BaseModel):
    """
    Immutable proof that a claim was verified against a ground-truth source.
    Produced by resolve_claim when outcome == VERIFIED.
    """

    task_id: str
    claim_ref: str
    evidence_hash: str = Field(
        ..., description="SHA-256 of the hashed adapter response"
    )
    verified_at: str = Field(..., description="ISO 8601 timestamp")


class BiasAlert(BaseModel):
    """Alert raised when a verification mismatch exceeds a severity threshold."""

    alert_id: str
    severity: AlertSeverity
    metric: str
    threshold: float
    linked_event_id: str


class OverrideAction(BaseModel):
    """
    A HITL override action with mandatory rationale.
    Rejected without a non-empty rationale_hash (REQ-HITL-001).
    Implemented in full in Phase 11 (HITL Orchestrator).
    """

    override_id: str
    case_id: str
    actor_id: str
    rationale_hash: str = Field(
        ..., description="SHA-256 of the rationale text; never empty"
    )
    decision: OverrideDecision


# ---------------------------------------------------------------------------
# Pipeline evaluators (Workstream A)
# ---------------------------------------------------------------------------


class EvaluatorCategory(StrEnum):
    SAFETY = "safety"
    BIAS = "bias"
    DATA_LEAKAGE = "data_leakage"
    ADVERSARIAL = "adversarial"
    CALIBRATION = "calibration"
    VALIDITY = "validity"
    DRIFT = "drift"
    FIELD_PERFORMANCE = "field_performance"
    REPRESENTATIVENESS = "representativeness"


class EvaluatorOutcome(StrEnum):
    PASS = "pass"
    WARN = "warn"
    FAIL = "fail"
    SKIPPED = "skipped"


# Add a row here to omit a new optional field when it is unset.
_EVAL_SAMPLE_SET_OMIT = {
    "conditions": OMIT_EMPTY,
    "production_predictions": OMIT_EMPTY,
    "production_labels": OMIT_EMPTY,
    "reference_distribution": OMIT_EMPTY,
}

_OPTIONAL_INPUTS: dict[str, TypeAdapter[Any]] = {
    "conditions": TypeAdapter(dict[str, list[str]]),
    "production_predictions": TypeAdapter(list[FiniteFloat]),
    "production_labels": TypeAdapter(list[FiniteFloat]),
    "reference_distribution": TypeAdapter(dict[str, FiniteFloat]),
}

# threshold_overrides keys that hold a rate: above 0, at most 1.
_RATES = ("validity_min", "validity_declared", "positive_cut_off")


def _without_malformed_inputs(raw: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """`raw` without the unusable values of the optional inputs, and what was dropped.

    A set may have carried a key with one of these names before it meant anything, so
    a value the evaluators cannot use is ignored with a warning, never an error."""
    from opencomplai_core.evaluators.measurements import DEFAULT_LIMITS

    data, ignored = dict(raw), []

    def drop(name: str, why: str) -> None:
        data.pop(name, None)
        ignored.append(f"{name} ({why})")

    for name, adapter in _OPTIONAL_INPUTS.items():
        if name in data:
            try:
                data[name] = adapter.validate_python(data[name])
            except ValidationError:
                drop(name, "wrong type, or a number that is not finite")
    shares = data.get("reference_distribution")
    if shares and not (
        min(shares.values()) > 0 and abs(sum(shares.values()) - 1) <= 0.01
    ):
        drop("reference_distribution", "shares must be above 0 and sum to 1")
    labels = data.get("production_labels")
    if labels and len(labels) != len(data.get("production_predictions") or ()):
        drop("production_labels", "not one label per production prediction")
    if conditions := data.get("conditions"):
        # Without predictions, the lists only have to agree with each other.
        predictions = data.get("predictions")
        n = len(predictions) if isinstance(predictions, list) else 0
        n = n or max(map(len, conditions.values()))
        data["conditions"] = {k: v for k, v in conditions.items() if len(v) == n}
        ignored += [
            f"conditions.{k} (not one label per sample)"
            for k in conditions.keys() - data["conditions"].keys()
        ]
    overrides = data.get("threshold_overrides")
    if isinstance(overrides, dict):
        data["threshold_overrides"] = kept = dict(overrides)
        for key in {*DEFAULT_LIMITS, *_RATES} & overrides.keys():
            try:
                value = float(overrides[key])
            except (TypeError, ValueError):
                continue  # refused below, like any override that is not a number
            if not (0 < value <= 1 if key in _RATES else isfinite(value)):
                del kept[key]
                rule = "above 0 and at most 1" if key in _RATES else "finite"
                ignored.append(f"threshold_overrides.{key} (must be {rule})")
    return data, sorted(ignored)


class EvalSampleSet(BaseModel):
    """Customer-supplied evidence evaluators run against (airgap-safe)."""

    eval_set_id: str
    system_id: str
    commit_ref: str = "HEAD"
    task_type: str = "binary_classification"
    prompts: list[str] = Field(default_factory=list)
    outputs: list[str] = Field(default_factory=list)
    predictions: list[float] = Field(default_factory=list)
    labels: list[float] = Field(default_factory=list)
    protected_attributes: dict[str, list[str]] = Field(default_factory=dict)
    declared_output_fields: list[str] = Field(default_factory=list)
    threshold_overrides: dict[str, float] = Field(default_factory=dict)
    # Optional inputs of the validity, drift, field-performance and
    # representativeness evaluators. Left out of the serialised set when unset.
    conditions: dict[str, list[str]] = Field(
        default_factory=dict,
        description="Condition name -> one label per sample, e.g. lighting or channel.",
    )
    production_predictions: list[float] = Field(
        default_factory=list, description="Scores recorded in production."
    )
    production_labels: list[float] = Field(
        default_factory=list,
        description="Outcomes for production_predictions, same length.",
    )
    reference_distribution: dict[str, float] = Field(
        default_factory=dict,
        description="Group name -> declared share of the population; shares sum to 1.",
    )

    _ignored_inputs: list[str] = PrivateAttr(default_factory=list)

    @property
    def ignored_inputs(self) -> list[str]:
        """The optional inputs that were given and could not be used, and why."""
        return self._ignored_inputs

    @model_validator(mode="wrap")
    @classmethod
    def _ignore_malformed(
        cls, data: Any, handler: ModelWrapValidatorHandler[EvalSampleSet]
    ) -> EvalSampleSet:
        if not isinstance(data, dict):
            return handler(data)
        data, ignored = _without_malformed_inputs(data)
        sample_set = handler(data)
        sample_set._ignored_inputs = ignored
        return sample_set

    @model_serializer(mode="wrap")
    def _omit_unset(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        return omit_by_table(self, handler(self), _EVAL_SAMPLE_SET_OMIT)


SEED_EVAL_SET_ID = "SEED_PROMPT_INJECTION_V1"

# Why a metric was not measured, when the data is ours (`EvaluatorResult.metrics`).
BUNDLED_PROBE = "it ran on the bundled synthetic probe, not on data of this system"
BUNDLED_PROMPTS = "it ran on the bundled seed corpus, which is too small to show that a system is safe"

_EVALUATOR_RESULT_OMIT = {"metrics": OMIT_EMPTY, "advisory": OMIT_DEFAULT}


class EvaluatorResult(BaseModel):
    evaluator_id: str
    category: EvaluatorCategory
    outcome: EvaluatorOutcome
    score: float
    threshold: float
    metric_name: str
    sample_count: int
    skip_reason: str | None = None
    findings: list[str] = Field(default_factory=list)
    reference: str
    evidence_hash: str
    metrics: dict[str, str | None] = Field(
        default_factory=dict,
        description=(
            "Metric -> None when it was measured on the user's own data under a stated "
            "rule, else why it was not. Empty when the evaluator had no input. The only "
            "statement of what was measured: the score, the dossier, the overall "
            "outcome and the gap row read it."
        ),
    )
    advisory: bool = Field(
        default=False,
        description=(
            "The user gave no input made for this evaluator. Such a result never fails, "
            "and takes a gap row to Unverified at worst."
        ),
    )

    @property
    def measured(self) -> bool:
        """Every metric was measured: only then do the score and a pass count."""
        return bool(self.metrics) and not any(self.metrics.values())

    @property
    def on_bundled_probe(self) -> bool:
        """Even a failure says nothing about the user's system."""
        return BUNDLED_PROBE in self.metrics.values()

    @property
    def not_measured(self) -> str:
        """What was not measured and why, in plain words; empty when there is nothing."""
        by_reason: dict[str, list[str]] = {}
        for metric, why in self.metrics.items():
            if why:
                name, _, part = metric.partition(":")
                name = name.removesuffix("_complement").replace("_", " ")
                by_reason.setdefault(why, []).append(
                    f"{name} ({part})" if part else name
                )
        return "; ".join(
            f"{', '.join(names)}: {why}" for why, names in by_reason.items()
        )

    @model_serializer(mode="wrap")
    def _omit_unset(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        return omit_by_table(self, handler(self), _EVALUATOR_RESULT_OMIT)


# These state their metrics themselves. A report without the statement was written by a
# version that never checked what its scores were.
_STATES_METRICS = ("EVAL_BIAS_FAIRNESS_V1", "EVAL_CALIBRATION_V1")
_TEXT_CATEGORIES = (
    EvaluatorCategory.SAFETY,
    EvaluatorCategory.DATA_LEAKAGE,
    EvaluatorCategory.ADVERSARIAL,
)


class EvalReport(BaseModel):
    system_id: str
    commit_ref: str
    eval_set_id: str
    eval_set_version: str
    threshold_policy_hash: str
    results: list[EvaluatorResult]
    evaluators_run: int
    evaluators_failed: int
    evaluators_skipped: int
    overall_outcome: EvaluatorOutcome
    generated_at: str

    @model_validator(mode="after")
    def _state_metrics(self) -> EvalReport:
        """Fill `metrics` where an evaluator that ran did not state it."""
        for r in self.results:
            if r.metrics or r.outcome is EvaluatorOutcome.SKIPPED:
                continue
            why = None
            if r.evaluator_id in _STATES_METRICS:
                why = "the report does not say, so run the evaluation again"
            elif (
                self.eval_set_id == SEED_EVAL_SET_ID
                and r.outcome is EvaluatorOutcome.PASS
                and r.category in _TEXT_CATEGORIES
            ):
                why = (
                    BUNDLED_PROMPTS  # a failure is the system's own output, and counts
                )
            r.metrics = {r.metric_name: why}
        return self


class EvalSummary(BaseModel):
    """Compact eval block embedded in ScanStatusArtifact."""

    eval_set_id: str
    eval_set_version: str
    threshold_policy_hash: str
    overall_outcome: EvaluatorOutcome
    failed_evaluator_ids: list[str] = Field(default_factory=list)
    skipped_evaluators: dict[str, str] = Field(default_factory=dict)
    evidence_hashes: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# HITL reviewer queue (Workstream B)
# ---------------------------------------------------------------------------


class ReviewItemState(StrEnum):
    QUEUED = "queued"
    ASSIGNED = "assigned"
    DECIDED = "decided"
    EXPIRED = "expired"


class ReviewReason(StrEnum):
    LOW_CONFIDENCE = "low_confidence"
    EVALUATOR_FAIL = "evaluator_fail"
    MODIFICATION_TRAP = "modification_trap"
    POLICY_BLOCK = "policy_block"
    MANUAL = "manual"
    MANIFEST_DISCREPANCY = "manifest_discrepancy"
    EVIDENCE_STALE = "evidence_stale"
    MANIFEST_CHANGE = "manifest_change"


class ReviewItem(BaseModel):
    review_id: str
    tenant_id: str
    system_id: str
    commit_ref: str
    reason: ReviewReason
    state: ReviewItemState
    payload_ref: str
    context_ref: str
    reviewer_group: str | None = None
    assigned_to: str | None = None
    idempotency_key: str
    created_at: str
    expires_at: str | None = None
    decided_at: str | None = None
    linked_override_id: str | None = None


class ReviewDecisionRequest(BaseModel):
    review_id: str
    actor_id: str
    decision: OverrideDecision
    rationale: str
    idempotency_key: str


class RedactedReviewContext(BaseModel):
    """Reviewer-safe context — no raw prompts, outputs, or PII."""

    review_id: str
    reason: ReviewReason
    detector_ids: list[str] = Field(default_factory=list)
    masked_excerpts: list[str] = Field(default_factory=list)
    aggregate_counts: dict[str, int] = Field(default_factory=dict)
    evidence_hashes: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Control instance registry (CTRL-MODEL)
# ---------------------------------------------------------------------------


class ControlState(StrEnum):
    """Lifecycle state of a single {system, obligation} control instance."""

    SATISFIED = "satisfied"
    EVIDENCE_MISSING = "evidence_missing"
    EVIDENCE_STALE = "evidence_stale"
    PENDING_REVIEW = "pending_review"
    WAIVED = "waived"


class ControlInstance(BaseModel):
    """
    Binds {tenant, system, owner, evidence} to a single compliance obligation.

    One ControlInstance exists per (tenant_id, system_id, obligation_id) triple;
    `control_id` is the deterministic identity computed by
    `control_identity.make_control_id`, so repeated upserts across runs are
    idempotent rather than creating duplicate rows.
    """

    control_id: str = Field(
        ..., description="Deterministic sha256(tenant_id|system_id|obligation_id)[:32]"
    )
    tenant_id: str
    system_id: str
    obligation_id: str = Field(
        ..., description="Obligation identifier this control instance satisfies"
    )
    article_ref: str = Field(
        ..., description="EU AI Act article reference, e.g. 'Art. 9'"
    )
    owner: str | None = Field(
        None, description="Accountable owner for this control, if assigned"
    )
    state: ControlState
    evidence_refs: list[str] = Field(
        default_factory=list,
        description="Evidence-vault references backing this control",
    )
    ttl_days: int | None = Field(
        None,
        description=(
            "Per-control override for evidence freshness TTL, in days. "
            "Falls back to the control catalog default for this article/obligation "
            "when None; a catalog default of None means the control never goes stale."
        ),
    )
    last_assessed_at: str | None = Field(
        None, description="ISO 8601 timestamp of the last control assessment"
    )
    last_evidence_at: str | None = Field(
        None, description="ISO 8601 timestamp of the most recent evidence attached"
    )
    due_at: str | None = Field(
        None, description="ISO 8601 timestamp by which this control is next due"
    )
    waiver_rationale: str | None = Field(
        None, description="Rationale recorded when state is WAIVED"
    )
    waiver_source: Literal["exclusion", "manual"] | None = Field(
        None,
        description=(
            "Where a WAIVED state came from: a manifest exclusion (lifted when the "
            "exclusion is removed) or a manual waiver. None = unknown/legacy, "
            "treated as manual"
        ),
    )


class ControlSummaryRow(BaseModel):
    """One compact per-control row embedded in the artifact's `controls` block."""

    control_id: str
    article_ref: str
    state: ControlState
    owner: str | None = None
    due_at: str | None = None


class ControlsSummary(BaseModel):
    """Optional controls block embedded in `ScanStatusArtifact` (CTRL-ARTIFACT, D9).

    `summary` carries a count for every `ControlState` value (zero-filled for
    states with no matching control) so consumers never have to special-case a
    missing key. `items` carries one `ControlSummaryRow` per control instance,
    in the same order as the derived control list.
    """

    summary: dict[str, int] = Field(default_factory=dict)
    items: list[ControlSummaryRow] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Data-flow lineage (Workstream C)
# ---------------------------------------------------------------------------


class FlowNodeType(StrEnum):
    SOURCE = "source"
    RISK_ENGINE = "risk_engine"
    EVALUATOR = "evaluator"
    EVIDENCE_VAULT = "evidence_vault"
    EGRESS = "egress"
    DASHBOARD = "dashboard"


class FlowEdge(BaseModel):
    from_node: str
    to_node: str
    fields: list[str]
    evidence_hashes: list[str] = Field(default_factory=list)
    blocked: bool = False
    event_count: int = 0


class FlowNode(BaseModel):
    node_id: str
    node_type: FlowNodeType
    label: str


class LineageEvent(BaseModel):
    lineage_event_id: str
    system_id: str
    commit_ref: str | None = None
    from_node: str
    to_node: str
    fields: list[str]
    evidence_hashes: list[str] = Field(default_factory=list)
    blocked: bool = False
    occurred_at: str


class DataFlowGraph(BaseModel):
    system_id: str
    nodes: list[FlowNode]
    edges: list[FlowEdge]
    generated_at: str
    ledger_root_hash: str | None = None


# ---------------------------------------------------------------------------
# Hybrid scanner (Workstream Scanner)
# ---------------------------------------------------------------------------


class EvidenceKind(StrEnum):
    DEPENDENCY = "dependency"
    LOCKFILE_PACKAGE = "lockfile_package"
    IMPORT = "import"
    CALLSITE = "callsite"
    ENDPOINT = "endpoint"
    CONFIG_KEY = "config_key"
    MODEL_ARTIFACT = "model_artifact"
    NOTEBOOK_CELL = "notebook_cell"
    PROMPT_TEMPLATE = "prompt_template"
    DATAFLOW_HINT = "dataflow_hint"
    ROUTE_REACHABILITY = "route_reachability"


class SignalCategory(StrEnum):
    AI_SDK = "ai_sdk"
    ML_FRAMEWORK = "ml_framework"
    LLM_ORCHESTRATION = "llm_orchestration"
    INFERENCE_ENDPOINT = "inference_endpoint"
    MODEL_ARTIFACT = "model_artifact"
    EMBEDDINGS_VECTOR = "embeddings_vector"
    PROMPT_AGENT = "prompt_agent"
    BIOMETRIC = "biometric"
    SCORING_PROFILING = "scoring_profiling"
    PII_DATAFLOW = "pii_dataflow"
    AGENT_FRAMEWORK = "agent_framework"
    MCP_SERVER = "mcp_server"


class DiscrepancySeverity(StrEnum):
    NONE = "none"
    INFO = "info"
    MINOR = "minor"
    MAJOR = "major"
    CRITICAL = "critical"


class EvidenceScope(StrEnum):
    PROD = "prod"
    TEST = "test"
    DEV = "dev"
    DOCS = "docs"
    GENERATED = "generated"
    VENDOR = "vendor"
    UNKNOWN = "unknown"


class Reachability(StrEnum):
    REACHABLE_ENTRYPOINT = "reachable_entrypoint"
    INTERNAL_CALLCHAIN = "internal_callchain"
    IMPORT_ONLY = "import_only"
    MANIFEST_ONLY = "manifest_only"
    UNKNOWN = "unknown"


class EvidenceItem(BaseModel):
    evidence_id: str
    evidence_kind: EvidenceKind
    category: SignalCategory
    token_hash: str
    token_label: str
    locations: list[str]
    scope: EvidenceScope
    reachability: Reachability
    detector_id: str
    detector_version: str
    redaction_level: str
    rationale_code: str
    confidence: float
    intent_annotation: Any = None  # IntentAnnotation when opencomplai-ai is installed


class DetectionFinding(BaseModel):
    finding_id: str
    signal_category: SignalCategory
    evidence_ids: list[str]
    locations: list[str]
    mapped_taxonomy: list[str]
    strength: float
    scope: EvidenceScope
    reachability: Reachability
    confidence_rationale: list[str]
    reviewer_prompt: str


class ScoreBreakdown(BaseModel):
    detector_confidence: float
    evidence_strength: float
    scope_weight: float
    reachability_weight: float
    taxonomy_weight: float
    final_score: float
    rationale_codes: list[str]


class EuAiUsageEntry(BaseModel):
    location: str
    function: str
    usage_type: str
    file: str


class FlagRationale(BaseModel):
    """Structured explanation for why a callsite was flagged under the EU AI Act."""

    summary: str
    needed_action: str = ""
    matched_signals: list[str] = Field(default_factory=list)
    gate_reason: str | None = None
    regulation_ref: str = ""
    knowledge_entry_title: str | None = None
    declared_purpose_used: bool = False


class EuAiRegulatoryFinding(BaseModel):
    location: str
    function: str
    risk_tier: str
    annex_iii_area: int | None = None
    eu_obligation: list[str] = Field(default_factory=list)
    explanation: str | None = None
    needed_action: str | None = None
    rationale: FlagRationale | None = None


CANDIDATE_REASON_IMPORTED_NOT_CLASSIFIED: Final = "imported_not_classified"


class EuAiCandidate(BaseModel):
    """A lead for a person: an AI library is imported but yields no signal.

    Not a finding. There is no tier, area, severity or confidence field on
    purpose, so a candidate cannot be mistaken for a classification.
    """

    library: str
    file: str
    line: int = Field(ge=1, description="1-based line of the import")
    reason: Literal["imported_not_classified"] = (
        CANDIDATE_REASON_IMPORTED_NOT_CLASSIFIED
    )


PROPOSAL_LEAD_REASON: Final = "deterministic_matcher"


class EuAiProposalLead(BaseModel):
    """A lead for a person, not a finding: the deterministic matcher saw an
    Annex III area signal at a call site. No tier, severity or obligation field
    on purpose; it never enters the artifact, the proposal or an exit code.
    """

    reason: Literal["deterministic_matcher"] = PROPOSAL_LEAD_REASON
    file: str
    line: int = Field(ge=1)
    function: str
    annex_iii_area: int = Field(ge=1, le=8)
    confidence_band: Literal["low", "medium", "high"]
    signals: list[str] = Field(default_factory=list)


class EuAiScanSummary(BaseModel):
    """Structured EU AI Act scan output (--ai-intent).

    ``candidates`` and ``proposal_leads`` are leads, not findings: they are
    excluded from ``regulatory_finding_count``, from ``report_hash``, from the
    proposal and from every exit code. A default scan carries a block with
    ``proposal_leads`` alone when the deterministic matcher found any.
    """

    capabilities: list[EuAiUsageEntry] = Field(default_factory=list)
    prohibited: list[EuAiRegulatoryFinding] = Field(default_factory=list)
    high_risk: list[EuAiRegulatoryFinding] = Field(default_factory=list)
    limited_risk: list[EuAiRegulatoryFinding] = Field(default_factory=list)
    gated_callsite_count: int = 0
    regulatory_finding_count: int = 0
    candidates: list[EuAiCandidate] = Field(default_factory=list)
    proposal_leads: list[EuAiProposalLead] = Field(default_factory=list)

    @model_serializer(mode="wrap")
    def _omit_empty_leads(
        self, handler: SerializerFunctionWrapHandler, info: SerializationInfo
    ) -> dict[str, Any]:
        # JSON output (reports, sidecars, goldens) stays byte-identical when
        # there is no lead; python-mode dumps keep the field.
        data = handler(self)
        if info.mode == "json":
            omit_by_table(self, data, {"proposal_leads": OMIT_EMPTY})
        return data


class UnapprovedAiEndpoint(BaseModel):
    """A call to a public AI vendor that the project's endpoint policy does not
    approve (opt-in: ``scan.ai_endpoint_policy`` in ``opencomplai.yaml``).

    Heuristic and shipping code only: an SDK import or a public API host named
    in a file. It cannot tell a vendor SDK pointed at a self-hosted server from
    one calling the vendor, so a person confirms each row.
    """

    provider: str
    kind: Literal["sdk_import", "public_api_url"]
    location: str = Field(description="file:line")
    detail: str = Field(description="The imported module or the API host")


class CorroborationReport(BaseModel):
    scan_id: str
    system_id: str
    commit_ref: str
    scanner_version: str
    input_digest: str
    config_hash: str
    detector_versions: dict[str, str]
    declared_purpose: str
    declared_categories: list[str]
    evidence: list[EvidenceItem]
    findings: list[DetectionFinding]
    detected_categories: list[str]
    discrepancies: list[str]
    score_breakdown: dict[str, ScoreBreakdown]
    severity: DiscrepancySeverity
    feature_summary: dict[str, int]
    cache_summary: dict[str, int]
    skipped_paths: list[str]
    skip_reasons: dict[str, int] = Field(default_factory=dict)
    excluded_directories: list[str] = Field(
        default_factory=list,
        description=(
            "Directory prefixes pruned by an .ocignore pattern (SCAN-OCIGNORE). "
            "Previously discarded entirely, which made excluding the exact tree "
            "under audit produce a report identical to a genuinely clean one."
        ),
    )
    exclusion_flags: list[str] = Field(
        default_factory=list,
        description=(
            "Heuristic notices about .ocignore patterns that name AI-related "
            "paths. Advisory, never a verdict: a reviewer decides whether an "
            "exclusion is legitimate. Newly-added ones are labelled as such."
        ),
    )
    limits_hit: list[str]
    warnings: list[str]
    detector_errors: list[str]
    scan_errors: list[str] = Field(
        default_factory=list,
        description="Incomplete-scan / detector / limit failures surfaced for gating",
    )
    baseline_ref: str | None
    generated_at: str
    report_hash: str
    eu_ai_scan: EuAiScanSummary | None = None
    # In-process only (excluded from every dump, so no JSON, golden or
    # report_hash change): the commit-independent tree digest that
    # `scan --propose` stores and `check` compares.
    source_tree_sha256: str = Field(default="", exclude=True)
    # In-process only, same as above: the 0.12.0-semantics digest (no written-
    # files manifest applied) that the proposal gate also accepts.
    source_tree_sha256_legacy: str = Field(default="", exclude=True)
    proposal_status: str | None = Field(
        default=None,
        description=(
            "Classification-proposal state (confirmed, unconfirmed, stale, "
            "absent) set by `check` only; omitted when None."
        ),
    )
    default_scan_coverage: dict[str, Any] | None = Field(
        default=None,
        description=(
            "Statement of what the default scan covers per Annex III area "
            "(a statement about the tool, not a verdict); omitted when None."
        ),
    )

    unapproved_ai_endpoints: list[UnapprovedAiEndpoint] | None = Field(
        default=None,
        description=(
            "Calls to public AI APIs the project's endpoint policy does not "
            "approve. None when no policy is set (the field is then omitted); "
            "a list, possibly empty, when it is. Any row makes `scan` exit 1."
        ),
    )

    @model_serializer(mode="wrap")
    def _omit_unset_proposal_status(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, Any]:
        # A report without a status serialises byte-for-byte as before.
        return omit_by_table(
            self,
            handler(self),
            {
                "proposal_status": OMIT_NONE,
                "default_scan_coverage": OMIT_NONE,
                "unapproved_ai_endpoints": OMIT_NONE,
            },
        )


DISCLAIMER_V1 = (
    "OpenComplAI produces structured compliance evidence and heuristics. "
    "It does not certify EU AI Act compliance or constitute legal advice."
)

# Framework-neutral wording for every framework other than the EU AI Act.
DISCLAIMER_V2 = (
    "OpenComplAI produces structured compliance evidence and heuristics. "
    "It does not certify compliance with any law, regulation or framework, "
    "or constitute legal advice."
)


class ScanOutputEnvelope(BaseModel):
    """Versioned JSON wrapper for CLI scan/gaps/report output.

    This is **not** the signed `ScanStatusArtifact` produced by `opencomplai check`.
    Auditors should treat envelopes as machine-readable CLI output only.
    """

    schema_version: str = "1.0"
    tool_name: str = "opencomplai"
    tool_version: str
    disclaimer: str = DISCLAIMER_V1
    generated_at: str
    scan_errors: list[str] = Field(default_factory=list)
    payload: dict[str, Any]


class ScanSummary(BaseModel):
    """Compact scan block embedded in ScanStatusArtifact."""

    scan_id: str
    scanner_version: str
    severity: DiscrepancySeverity
    detected_categories: list[str] = Field(default_factory=list)
    discrepancies: list[str] = Field(default_factory=list)
    report_hash: str
    evidence_hashes: list[str] = Field(
        default_factory=list, description="SHA-256 hashes of evidence objects"
    )
    detector_errors: list[str] = Field(
        default_factory=list,
        description=(
            "Detector/scan failures from the full report, carried forward so a "
            "receiving server can tell severity:none apart from an incomplete "
            "scan rather than seeing only a passing severity."
        ),
    )


# ---------------------------------------------------------------------------
# Gap report (opencomplai gaps)
# ---------------------------------------------------------------------------


class GapStatus(StrEnum):
    """Per-article compliance status shown by `opencomplai gaps`."""

    MET = "met"
    PARTIAL = "partial"
    MISSING = "missing"
    UNVERIFIED = "unverified"


class ArticleGapSource(StrEnum):
    """Which subsystem produced an ArticleGapStatus row's evidence."""

    RULE = "rule"
    OBLIGATION = "obligation"
    SCAN = "scan"
    EVALUATOR = "evaluator"
    ARTIFACT = "artifact"
    ATTESTATION = "attestation"  # provider attestation from the manifest
    CROSSWALK = "crosswalk"  # re-projected from another framework's rows
    MANIFEST = "manifest"  # derived from a manifest field


class ConfidenceLabel(StrEnum):
    """Honesty label for gap / report surfaces (heuristic aid, not legal determination)."""

    HEURISTIC_ESTIMATE = "heuristic_estimate"
    NOT_ASSESSED = "not_assessed"
    MEASURED = "measured"
    ATTESTED = "attested"


# Add a row here to omit a new optional field when it is unset.
_ARTICLE_GAP_STATUS_OMIT = {
    "corroborated": OMIT_NONE,
    "evidence_class": OMIT_NONE,
    "warning_codes": OMIT_NONE,
    "fail_codes": OMIT_NONE,
    "run_state": OMIT_NONE,
    "agent_findings": OMIT_NONE,
}


class UkAgentFinding(BaseModel):
    """One agent's verdict inside a UK_AGENTIC row (D-36: the id is a slug-style
    label, never free text; tool and model names never appear)."""

    model_config = ConfigDict(extra="forbid")

    agent_id: str = Field(
        ..., max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:\-]{0,127}$"
    )
    status: GapStatus
    warning_codes: list[str] = Field(default_factory=list)


class ArticleGapStatus(BaseModel):
    """Met/Partial/Missing/Unverified status for a single EU AI Act article."""

    article: str = Field(..., description="EU AI Act article reference, e.g. 'Art. 6'")
    status: GapStatus
    source: ArticleGapSource
    evidence_ref: str = Field(
        ...,
        description="Rule id, obligation id, evaluator id, or scan finding reference",
    )
    rationale: str = ""
    confidence: float | None = Field(
        None, description="Heuristic confidence 0-1; null when not assessed"
    )
    confidence_label: ConfidenceLabel = ConfidenceLabel.HEURISTIC_ESTIMATE
    disclaimer_ref: str = "DISCLAIMER_V1"
    corroborated: bool | None = Field(
        default=None,
        description=(
            "Set on a row decided by an attestation next to a corroborating "
            "source: true when evidence was found, false when it was not; "
            "omitted when None"
        ),
    )
    evidence_class: Literal["machine", "hybrid", "organisational"] | None = Field(
        default=None,
        description=(
            "How the row can be decided, from pack data: machine (a source other "
            "than an attestation can decide it), hybrid (a probe corroborates an "
            "attestation) or organisational (attestation by nature); omitted "
            "when None"
        ),
    )
    # UK_AGENTIC (0.17.0), all omitted when None so legacy bytes hold.
    warning_codes: list[str] | None = Field(
        default=None,
        description="Closed enum of warning codes (UK_AGENTIC); omitted when None",
    )
    fail_codes: list[str] | None = Field(
        default=None,
        description="Closed enum of fail codes (UK_AGENTIC); omitted when None",
    )
    run_state: Literal["not_run", "error"] | None = Field(
        default=None,
        description="Set on an Unverified row whose check could not run; omitted when None",
    )
    agent_findings: list[UkAgentFinding] | None = Field(
        default=None,
        description="Per-agent verdicts (UK_AGENTIC drill-in); omitted when None",
    )

    @model_serializer(mode="wrap")
    def _omit_unset_corroborated(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, Any]:
        return omit_by_table(self, handler(self), _ARTICLE_GAP_STATUS_OMIT)


class PrincipleStatus(BaseModel):
    """Rollup Met/Partial/Missing/Unverified status for one of the 6 EU Trustworthy
    AI principles, derived from the article-level rows already in a GapReport."""

    principle_id: str = Field(..., description="e.g. 'accountability'")
    title: str
    status: GapStatus
    articles: list[str] = Field(
        default_factory=list,
        description="Article references rolled up into this principle",
    )


class PrincipleSummary(BaseModel):
    """6-principle rollup of a GapReport, additive to `opencomplai gaps --output json`."""

    principles: list[PrincipleStatus] = Field(default_factory=list)


# Add a row here to omit a new optional field when it is unset.
_GAP_REPORT_OMIT = {"not_applicable": OMIT_EMPTY}


class GapReport(BaseModel):
    """Per-article Met/Partial/Missing/Unverified projection (opencomplai gaps).

    Purely a read-only projection of already-deterministic rule/obligation/scan/eval
    outputs — introduces no new analysis logic and does not affect exit codes.
    """

    system_id: str
    commit_ref: str
    generated_at: str
    articles: list[ArticleGapStatus] = Field(default_factory=list)
    evidence_hashes: list[str] = Field(default_factory=list)
    principle_summary: PrincipleSummary | None = Field(
        None, description="6-principle rollup, populated by `opencomplai gaps`"
    )
    not_applicable: dict[str, str] = Field(
        default_factory=dict,
        description="Article -> reason it does not apply; omitted when empty",
    )

    @model_serializer(mode="wrap")
    def _omit_unset_fields(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, Any]:
        return omit_by_table(self, handler(self), _GAP_REPORT_OMIT)


class RmfSubcategoryStatus(BaseModel):
    """Met/Partial/Missing/Unverified status for one NIST AI RMF 1.0
    subcategory (CP-16, D-3c).

    A re-projection of `ArticleGapStatus` rows already computed for
    `EU_AI_ACT` by `gap_report.py`, keyed through the subcategory's own
    `eu_ai_act` mapping in `data/nist_ai_rmf_subcategories.json` — no new
    scanner or evaluator backs this. A subcategory with no EU AI Act mapping
    reads Met only from a provider attestation (`confidence_label`
    "attested"). A mapping's `confidence` never gets upgraded when
    re-projected here (see `nist_rmf_report.py`), and `needs_founder_review`
    is always `True`: this content has not been confirmed by a human reviewer.
    """

    subcategory: str = Field(..., description="e.g. 'GOVERN 1.1'")
    function: RmfFunction
    category: str = Field(..., description="e.g. 'GOVERN 1'")
    status: GapStatus
    mapping_confidence: str | None = Field(
        None,
        description=(
            "The lowest mapping confidence ('low'|'medium'|'high') of the EU AI "
            "Act articles this verdict was re-projected from; None when no "
            "mapped article contributed (unmapped, absent or attested)."
        ),
    )
    confidence_label: ConfidenceLabel = ConfidenceLabel.NOT_ASSESSED
    source_eu_ai_act_articles: list[str] = Field(
        default_factory=list,
        description="EU AI Act articles this verdict was derived from (citation trail)",
    )
    rationale: str = ""
    needs_founder_review: bool = Field(default=True, title="Needs Review")
    disclaimer_ref: str = "DISCLAIMER_V1"


class NistRmfReport(BaseModel):
    """Per-subcategory NIST AI RMF 1.0 gap report (`opencomplai gaps --target
    NIST_AI_RMF`), re-projected from an existing EU_AI_ACT `GapReport`.

    Introduces no new analysis: every re-projected row cites the EU AI Act
    evidence (`source_eu_ai_act_articles`) it was derived from, and every
    other row is unassessed or attested. See `nist_rmf_report.py`.
    """

    system_id: str
    commit_ref: str
    generated_at: str
    subcategories: list[RmfSubcategoryStatus] = Field(default_factory=list)


class FrameworkReport(BaseModel):
    """One framework's per-requirement verdicts in a multi-framework run.

    `report.articles` carries one row per requirement; ids other than the
    EU AI Act's are prefixed with the framework key (e.g. "NIST_AI_RMF:GOVERN 1.1").
    """

    framework: str = Field(
        ..., description="Framework registry key, e.g. 'NIST_AI_RMF'"
    )
    label: str = Field(..., description="Human-readable framework name")
    data_version: str = Field(
        ..., description="Short hash of the framework data the verdicts came from"
    )
    derived_from: str | None = Field(
        None,
        description=(
            "Framework whose evidence these verdicts were re-projected from; "
            "None when the framework was evaluated natively"
        ),
    )
    disclaimer_ref: str
    gated: bool = Field(False, description="True when this framework gates the run")
    excluded: dict[str, str] = Field(
        default_factory=dict,
        description="Requirement id -> reason, as declared in framework_inputs",
    )
    applicability: dict[str, str] | None = Field(
        default=None,
        description=(
            "Framework-level outcome ('outcome': applies, voluntary or "
            "not_applicable) and its 'reason', from the pack's applicability "
            "file; left out when the pack has none"
        ),
    )
    report: GapReport

    @model_serializer(mode="wrap")
    def _omit_unset_applicability(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, Any]:
        return omit_by_table(self, handler(self), {"applicability": OMIT_NONE})
