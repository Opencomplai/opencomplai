# Manifest fields

`system-manifest.json` describes one AI system. `opencomplai init` writes it, `opencomplai checker` and
`init --interactive` can fill part of it, and every command that assesses a system reads it. This page lists
every field the manifest accepts in 0.17.0, what it holds, and what reads it.

Only two fields are required. This is a valid manifest:

```json
{
  "system_id": "cv-screen",
  "intended_purpose": "Ranks job applicants for recruitment"
}
```

A key the manifest does not define is dropped with a warning (a typo would otherwise vanish). Pass
`--strict` to `check` to make it exit `2` instead. [`opencomplai validate-manifest`](../cli/validate-manifest.md)
loads the file and reports what it found.

!!! note "Write the file without a byte order mark"
    The manifest is read as UTF-8. On Windows, `Set-Content` and `Out-File` in PowerShell 5 can add a byte order
    mark, and the file is then rejected with `Unexpected UTF-8 BOM` (exit `2`). Create it with
    `opencomplai init`, or save it as plain UTF-8 from your editor.

Most fields are free text the provider writes. The tool records them verbatim, never verifies them against your
system, and never invents a value. A field that is empty leaves a placeholder in the document that needs it,
and nothing more.

## Identity and classification

| Field | Type | Default | What it holds and what reads it |
|---|---|---|---|
| `system_id` | string, required | none | A unique name for the system. It names the artifact, the acceptance records under `.opencomplai/acceptances/`, the halt state, and the sample set (`--sample-set` must carry the same `system_id`). |
| `intended_purpose` | string, required | none | What the system does, in plain words. The risk rules classify the system from this text ([Control codes](../concepts/control-codes.md)), the scan compares the code with it, and the dossier and the model card quote it. Write what the system really does. |
| `high_risk_presumption` | boolean | `false` | The provider presumes the system is high-risk. It does not change a rule result. It makes the dossier require Annex IV Sections 3, 4, 6, 7, 8 and 9 (`docs generate` refuses an incomplete one), and it marks the system high-risk for the FRIA. A watched field. |
| `commit_ref` | string | `HEAD` | The version label written into the dossier, report, instructions for use, FRIA and model card. `check` takes its own `--commit-ref` (default `HEAD`, resolved to the real commit) and does not read this field. |
| `compliance_target` | `EU_AI_ACT` or `NIST_AI_RMF` | `EU_AI_ACT` | The single framework to assess. Superseded by `compliance_targets`. |
| `compliance_targets` | list of framework keys | unset | Frameworks to assess side by side, for example `["EU_AI_ACT", "NIST_AI_RMF"]`. Takes precedence over `compliance_target`. Valid keys: `EU_AI_ACT`, `NIST_AI_RMF`, `ISO_IEC_42001`, `ISO_IEC_27090`, `ISO_IEC_27001`, `ISO_IEC_42005`, `ISO_IEC_23894`, `SOC_2`, `NIS2`, `DORA`, `EBA`, `EIOPA_AI`, `GDPR`, `CRA`, `ETSI_EN_304_223`, `UK_AGENTIC`. Any other key exits `2`. See [Frameworks](../frameworks/index.md). |
| `framework_inputs` | map | empty | Per framework: exclusions, attestations and scope answers. See [below](#framework_inputs). |

## Roles and applicability

| Field | Type | Default | What it holds and what reads it |
|---|---|---|---|
| `operator_role` | string | unset | The primary EU AI Act role (`provider`, `deployer` and so on), written by the checker. A watched field. |
| `operator_roles` | list of strings | empty | Every role the checker found. Omitted when empty. A watched field. See [Roles and applicability](../concepts/roles-and-applicability.md). |
| `checker_session` | object | unset | A reference to the applicability checker run. See [below](#checker_session). |
| `organisation_size` | `micro`, `small`, `medium` or `large` | unset | The size class. Only `micro` is used today: the quality-management document scales down for it. |

The autonomy register that [`agents register`](../cli/agents.md#agents-register) exports also derives a
`system_role` from `operator_role` and `operator_roles`. See that page for the values and which dashboard
routes include the field.

## Annex IV technical documentation inputs

These feed `opencomplai docs generate`. For a high-risk system the dossier is refused (exit `2`) while the
sections it requires are placeholders; see [Annex IV coverage](../concepts/annex-iv-coverage.md) for the full
table of which point each field fills.

| Field | Type | Annex IV point |
|---|---|---|
| `training_data_description` | string | Section 2: training data sources, provenance and curation. A watched field. |
| `model_architecture` | string | Section 2: the model and its core design. A watched field. |
| `performance_metrics` | map of name to number | Sections 2 and 4: named metrics. Merged with scores from an eval report, except those that were [not measured](../concepts/evaluators.md#what-was-measured). |
| `known_limitations` | list of strings | Section 2: known limitations and failure modes. |
| `human_oversight_measures` | list of strings | Section 3: concrete human-in-the-loop controls. |
| `monitoring_approach` | string | Section 3: how the system is monitored in production. |
| `incident_response_procedure` | string | Section 3: a pointer to, or a summary of, the incident-response procedure. |
| `metrics_appropriateness_rationale` | string | Section 4: why the metrics fit the purpose. |
| `lifecycle_changes` | list of strings | Section 6: relevant changes through the lifecycle. |
| `change_log_reference` | string | Section 6: a pointer to the change log. |
| `harmonised_standards` | list of strings | Section 7: harmonised standards applied. |
| `alternative_solutions` | string | Section 7: solutions used where no harmonised standard was applied. |
| `eu_declaration_of_conformity_ref` | string | Section 8: a reference to the EU declaration of conformity. |
| `eu_declaration_of_conformity_sha256` | string | Section 8: SHA-256 of the signed declaration, so a verifier can check the file. |
| `post_market_monitoring_plan_ref` | string | Section 9: a pointer to the post-market monitoring plan. |
| `post_market_monitoring_summary` | string | Section 9: a summary of that plan. |
| `record_keeping` | object | Article 12. See [below](#record_keeping). |

## Declarations that feed the gap report

| Field | Type | What reads it |
|---|---|---|
| `human_oversight` | object | Article 14 row of the gap report (reads `Partial` at most, never `Met`) and the oversight log. A watched field. See [below](#human_oversight). |
| `agent_inventory` | object | Articles 12, 14, 15 and 26 of the gap report, `opencomplai agents`, and the UK agentic pack. See [Agents](../concepts/agents.md) and [UK agentic manifest fields](uk-agentic-manifest-fields.md). |
| `incident_contacts` | list of objects | Who `opencomplai incident` shows as still to notify. See [below](#incident_contacts). |
| `imported_evidence` | map | Provenance of values imported from a model card (`init --from-model-card`) and of deployer packs received (`deployer-pack import`). `check` and `gaps` read only the deployer-pack entries, as an Article 26 row that reads `Partial` at most. See [below](#imported_evidence). |

## Instructions for use (Article 13(3))

These are read by `opencomplai instructions generate` and the model card. Each fills one point of Article 13(3);
a point left empty stays a placeholder.

| Field | Type | Article 13(3) point |
|---|---|---|
| `provider_contact` | string | (a) The provider's identity and contact details. |
| `foreseeable_misuse` | list of strings | (b)(iii) Known or foreseeable circumstances, including misuse, that may lead to risk. |
| `input_data_specifications` | string | (b)(vi) Specifications for the input data. |
| `predetermined_changes` | list of strings | (c) Changes to the system pre-determined at the initial conformity assessment. |
| `expected_lifetime_and_maintenance` | string | (e) Expected lifetime and maintenance and care measures. |
| `log_interpretation` | string | (f) How to collect, store and interpret the logs. |

## Nested objects

### `framework_inputs`

A map from a framework key to an object with up to three parts:

| Part | Holds |
|---|---|
| `excluded` | Requirement id to the reason it does not apply to you. An excluded row leaves the report and never fails a gate. Not accepted for `EU_AI_ACT` or `UK_AGENTIC`. |
| `attested` | Requirement id to an attestation: `statement`, `attested_by` and `attested_at` (all required), and optionally `valid_until` (a date: the last day it counts), `evidence` (a list of `{kind: link\|file\|record, ref, sha256?}`) and `record_id`. A row reads `Met` once one is recorded and `Unverified` again after `valid_until`. For `EU_AI_ACT` only Art. 4 and Art. 20 take one. |
| `scope` | Yes or no answers that take rows out of scope: `trains_models`, `uses_retrieval`, `public_api`, plus any other key a pack reads. Only `false` takes a row out. |

Unknown keys inside `framework_inputs` exit `2`. Details and examples are on [Frameworks](../frameworks/index.md).

### `checker_session`

Written by [`opencomplai checker`](../cli/checker.md) or `init --interactive`.

| Key | Type | Meaning |
|---|---|---|
| `checker_version` | string, required | The checker catalog version, for example `checker-2026-10-26`. |
| `session_id` | string, required | A UUID for this run. |
| `completed_at` | string, required | ISO 8601 time the run finished. |
| `report_json_path` | string | Path to an exported checker report. Default empty. |
| `verdict` | string | The checker's tier label, for example `high_risk_ai_system` or `prohibited_practice`. `check` fails a prohibited or high-risk verdict. |
| `obligation_ids` | list of strings | The obligations the session found applicable. Decide which gap-report articles apply. |
| `rationale` | list of strings | Why each role or obligation applies. |
| `derogation_grounds` | list of strings | The Art. 6(3) answers the run relied on (`hr3_art_6_3`, `hr4_narrow_task`, `hr5_no_significant_risk`, `hr6_accessory`). Part of the acceptance fingerprint. |

### `record_keeping`

The declared Article 12 posture. Never checked against your system; the row reads `Partial` at most, and `Missing`
when logging is declared off.

| Key | Type | Default |
|---|---|---|
| `logging_enabled` | boolean | `false` |
| `log_retention_days` | whole number above 0 | unset |
| `evidence_vault_enabled` | boolean | `false` |

### `human_oversight`

A statement, never verified.

| Key | Type | Meaning |
|---|---|---|
| `roles` | list, at least one | Each role has `role` (required, unique ignoring case), `authority`, `can_intervene` (default `false`; left out, NIST AI RMF MANAGE 2.4 reads it as unknown), `conditions` (list), `training_ref` (a pointer, never opened). |
| `escalation` | string | The escalation path. |
| `evidence_refs` | list of strings | Paths or URLs, never opened or checked. |

`validate-manifest` warns when no role can intervene or a role has no `training_ref`.

### `incident_contacts`

A list of `{kind, party, contact}`. `kind` is `authority`, `deployer`, `importer` or `distributor`; `party` is
required; `contact` is optional. See [Incidents](../concepts/incidents.md).

### `imported_evidence`

Written by the CLI, not by hand. A model-card import writes `{source, status: "attested", source_file, card_sha256,
imported_on}` under the field's name. A deployer pack import writes `{source: "deployer_pack", status:
"imported_pack", source_file, pack_sha256, provider_system_id, verification: "verified"|"unsigned", signer_key_id?,
imported_on}` under `deployer_pack:<id>`.

## Watched fields

Eight values decide when an acceptance record or a control's evidence goes stale: `intended_purpose`,
`model_architecture`, `high_risk_presumption`, `training_data_description`, `operator_role`, `operator_roles`
(when not empty) and `human_oversight`, together with the checker session's `derogation_grounds`. Editing one
changes the manifest fingerprint. See [High-risk acceptance](../concepts/high-risk-acceptance.md) and
[Controls lifecycle](../concepts/controls.md).
