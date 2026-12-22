# ISO/IEC 42001:2023 AI management system

This page covers `ISO_IEC_42001`, a pack of 65 requirements: the management-system clauses 4 to 10 and the Annex A controls of ISO/IEC 42001:2023. The standard is voluntary and has no legal application dates. Nothing here is an audit, a certification or a legal assessment.

## What it is

A native pack. Each row has the clause or control id as printed, a short heading and a one-line note in this project's own words, starting `Evidence that`. The standard's text is not reproduced; buy the standard for it. Links to the EU AI Act, ISO/IEC 27001 and NIST AI RMF are the project's own judgement at low confidence.

## Does it apply to you

The pack asks four questions in the manifest under `framework_inputs.ISO_IEC_42001`:

| Question | An answer of no reads |
|---|---|
| Does the organisation develop, provide or use AI systems? | not applicable |
| Does a certification plan, customer contract or internal policy commit you to this framework? | no commitment (a yes reads applies) |
| Does the organisation develop AI systems or provide them to others? | not an AI provider |
| Does it rely on models, data or AI services from another party? | no third-party AI |

With no answers the pack reads voluntary. Confirm with your adviser.

## How rows are decided

Every row takes a provider attestation. 47 of 65 requirements checked from evidence as well: files and conventions in the repository corroborate the attestation. 18 of 65 are attestation only. The target is 28 of 65; the pack is above it. A scaffold left unfilled does not count as evidence. A row reads Met, Partial, Missing or Unverified.

| Evidence class | Rows |
|---|---|
| Machine | 0 |
| Hybrid | 47 |
| Organisational | 18 |

## Requirements

<!-- rows:start -->
| Requirement | Title | Evidence class | Sources | TTL days | Review |
| --- | --- | --- | --- | --- | --- |
| ISO_IEC_42001:Clause 4.1 | Understanding the organization and its context | organisational | attestation: ISO_IEC_42001:Clause 4.1 | 365 |  |
| ISO_IEC_42001:Clause 4.2 | Understanding the needs and expectations of interested parties | organisational | attestation: ISO_IEC_42001:Clause 4.2 | 365 |  |
| ISO_IEC_42001:Clause 4.3 | Determining the scope of the AI management system | hybrid | attestation: ISO_IEC_42001:Clause 4.3; artifact: scope_statement (corroborating) | 730 |  |
| ISO_IEC_42001:Clause 4.4 | AI management system | organisational | attestation: ISO_IEC_42001:Clause 4.4 | 365 |  |
| ISO_IEC_42001:Clause 5.1 | Leadership and commitment | organisational | attestation: ISO_IEC_42001:Clause 5.1 | 365 |  |
| ISO_IEC_42001:Clause 5.2 | AI policy | hybrid | attestation: ISO_IEC_42001:Clause 5.2; artifact: policy_ai (corroborating) | 365 |  |
| ISO_IEC_42001:Clause 5.3 | Roles, responsibilities and authorities | hybrid | attestation: ISO_IEC_42001:Clause 5.3; artifact: provider_qms_17_1_m (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42001:Clause 6.1.1 | General | organisational | attestation: ISO_IEC_42001:Clause 6.1.1 | 365 |  |
| ISO_IEC_42001:Clause 6.1.2 | AI risk assessment | hybrid | attestation: ISO_IEC_42001:Clause 6.1.2; artifact: risk_register (corroborating) | 365 |  |
| ISO_IEC_42001:Clause 6.1.3 | AI risk treatment | hybrid | attestation: ISO_IEC_42001:Clause 6.1.3; artifact: risk_register (corroborating); artifact: iso_iec_42001.soa_justification (corroborating) | 365 |  |
| ISO_IEC_42001:Clause 6.1.4 | AI system impact assessment | hybrid | attestation: ISO_IEC_42001:Clause 6.1.4; artifact: ai_impact_assessment#impacts (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42001:Clause 6.2 | AI objectives and planning to achieve them | hybrid | attestation: ISO_IEC_42001:Clause 6.2; artifact: objectives_record (corroborating) | 365 |  |
| ISO_IEC_42001:Clause 6.3 | Planning of changes | organisational | attestation: ISO_IEC_42001:Clause 6.3 | 365 |  |
| ISO_IEC_42001:Clause 7.1 | Resources | organisational | attestation: ISO_IEC_42001:Clause 7.1 | 365 | mapping not yet reviewed |
| ISO_IEC_42001:Clause 7.2 | Competence | hybrid | attestation: ISO_IEC_42001:Clause 7.2; artifact: competence_training_record (corroborating) | 365 |  |
| ISO_IEC_42001:Clause 7.3 | Awareness | hybrid | attestation: ISO_IEC_42001:Clause 7.3; artifact: competence_training_record (corroborating) | 365 |  |
| ISO_IEC_42001:Clause 7.4 | Communication | organisational | attestation: ISO_IEC_42001:Clause 7.4 | 365 | mapping not yet reviewed |
| ISO_IEC_42001:Clause 7.5 | Documented information | organisational | attestation: ISO_IEC_42001:Clause 7.5 | 365 | mapping not yet reviewed |
| ISO_IEC_42001:Clause 8.1 | Operational planning and control | organisational | attestation: ISO_IEC_42001:Clause 8.1 | 365 |  |
| ISO_IEC_42001:Clause 8.2 | AI risk assessment | hybrid | attestation: ISO_IEC_42001:Clause 8.2; artifact: risk_register (corroborating) | 365 |  |
| ISO_IEC_42001:Clause 8.3 | AI risk treatment | hybrid | attestation: ISO_IEC_42001:Clause 8.3; artifact: risk_register (corroborating) | 365 |  |
| ISO_IEC_42001:Clause 8.4 | AI system impact assessment | hybrid | attestation: ISO_IEC_42001:Clause 8.4; artifact: ai_impact_assessment#mitigations (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42001:Clause 9.1 | Monitoring, measurement, analysis and evaluation | hybrid | attestation: ISO_IEC_42001:Clause 9.1; artifact: post_market_monitoring_plan (corroborating) | 365 |  |
| ISO_IEC_42001:Clause 9.2 | Internal audit | hybrid | attestation: ISO_IEC_42001:Clause 9.2; artifact: internal_audit_report (corroborating) | 365 |  |
| ISO_IEC_42001:Clause 9.3 | Management review | hybrid | attestation: ISO_IEC_42001:Clause 9.3; artifact: management_review_minutes (corroborating) | 365 |  |
| ISO_IEC_42001:Clause 10.1 | Continual improvement | hybrid | attestation: ISO_IEC_42001:Clause 10.1; artifact: corrective_action_log (corroborating) | 365 |  |
| ISO_IEC_42001:Clause 10.2 | Nonconformity and corrective action | hybrid | attestation: ISO_IEC_42001:Clause 10.2; artifact: corrective_action_log (corroborating) | 365 |  |
| ISO_IEC_42001:A.2.2 | Written AI policy | hybrid | attestation: ISO_IEC_42001:A.2.2; artifact: policy_ai (corroborating) | 365 |  |
| ISO_IEC_42001:A.2.3 | Fit with other policies | organisational | attestation: ISO_IEC_42001:A.2.3 | 365 | mapping not yet reviewed |
| ISO_IEC_42001:A.2.4 | Periodic AI policy review | organisational | attestation: ISO_IEC_42001:A.2.4 | 365 |  |
| ISO_IEC_42001:A.3.2 | AI roles and duties | hybrid | attestation: ISO_IEC_42001:A.3.2; artifact: provider_qms_17_1_m (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42001:A.3.3 | Raising concerns about AI | organisational | attestation: ISO_IEC_42001:A.3.3 | 365 | mapping not yet reviewed |
| ISO_IEC_42001:A.4.2 | Documenting resources | hybrid | attestation: ISO_IEC_42001:A.4.2; artifact: technical_documentation_dossier (corroborating) | 365 |  |
| ISO_IEC_42001:A.4.3 | Data assets | hybrid | attestation: ISO_IEC_42001:A.4.3; artifact: data_provenance_sheet (corroborating) | 365 |  |
| ISO_IEC_42001:A.4.4 | Tools and tooling | hybrid | attestation: ISO_IEC_42001:A.4.4; artifact: etsi_en_304_223.ai_asset_inventory (corroborating) | 365 |  |
| ISO_IEC_42001:A.4.5 | Systems and compute | organisational | attestation: ISO_IEC_42001:A.4.5 | 365 | mapping not yet reviewed |
| ISO_IEC_42001:A.4.6 | People and skills | hybrid | attestation: ISO_IEC_42001:A.4.6; artifact: competence_training_record (corroborating) | 365 |  |
| ISO_IEC_42001:A.5.2 | Impact assessment process | hybrid | attestation: ISO_IEC_42001:A.5.2; artifact: ai_impact_assessment#purpose (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42001:A.5.3 | Recording impact assessments | hybrid | attestation: ISO_IEC_42001:A.5.3; artifact: ai_impact_assessment#review (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42001:A.5.4 | Impact on people and groups | hybrid | attestation: ISO_IEC_42001:A.5.4; artifact: ai_impact_assessment#affected parties (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42001:A.5.5 | Impact on society | hybrid | attestation: ISO_IEC_42001:A.5.5; artifact: ai_impact_assessment#impacts (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42001:A.6.1.2 | Goals for responsible AI development | hybrid | attestation: ISO_IEC_42001:A.6.1.2; artifact: objectives_record (corroborating) | 365 |  |
| ISO_IEC_42001:A.6.1.3 | Responsible design and development process | hybrid | attestation: ISO_IEC_42001:A.6.1.3; artifact: provider_qms_17_1_b (corroborating) | 365 |  |
| ISO_IEC_42001:A.6.2.2 | Requirements and specifications | hybrid | attestation: ISO_IEC_42001:A.6.2.2; artifact: technical_documentation_dossier (corroborating) | 365 |  |
| ISO_IEC_42001:A.6.2.3 | Design and development records | hybrid | attestation: ISO_IEC_42001:A.6.2.3; artifact: technical_documentation_dossier (corroborating) | 365 |  |
| ISO_IEC_42001:A.6.2.4 | Verification and validation | hybrid | attestation: ISO_IEC_42001:A.6.2.4; artifact: evaluation_evidence (corroborating); evaluator: EVAL_ADVERSARIAL_V1 (corroborating) | 180 | mapping not yet reviewed |
| ISO_IEC_42001:A.6.2.5 | Releasing the system | organisational | attestation: ISO_IEC_42001:A.6.2.5 | 365 | mapping not yet reviewed |
| ISO_IEC_42001:A.6.2.6 | Running and monitoring the system | hybrid | attestation: ISO_IEC_42001:A.6.2.6; artifact: post_market_monitoring_plan (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42001:A.6.2.7 | Technical documentation | hybrid | attestation: ISO_IEC_42001:A.6.2.7; artifact: provider_qms_bundle (corroborating) | 180 |  |
| ISO_IEC_42001:A.6.2.8 | Keeping event logs | hybrid | attestation: ISO_IEC_42001:A.6.2.8; artifact: event_log_evidence (corroborating) | 90 | mapping not yet reviewed |
| ISO_IEC_42001:A.7.2 | Data for building and improving the system | hybrid | attestation: ISO_IEC_42001:A.7.2; artifact: data_provenance_sheet (corroborating) | 365 |  |
| ISO_IEC_42001:A.7.3 | Obtaining data | hybrid | attestation: ISO_IEC_42001:A.7.3; artifact: data_provenance_sheet (corroborating) | 365 |  |
| ISO_IEC_42001:A.7.4 | Data quality | hybrid | attestation: ISO_IEC_42001:A.7.4; evaluator: EVAL_BIAS_FAIRNESS_V1 (corroborating) | 180 |  |
| ISO_IEC_42001:A.7.5 | Where the data came from | hybrid | attestation: ISO_IEC_42001:A.7.5; artifact: data_provenance_sheet (corroborating) | 365 |  |
| ISO_IEC_42001:A.7.6 | Preparing data | hybrid | attestation: ISO_IEC_42001:A.7.6; artifact: data_provenance_sheet (corroborating) | 365 |  |
| ISO_IEC_42001:A.8.2 | User-facing documentation and information | hybrid | attestation: ISO_IEC_42001:A.8.2; artifact: deployer_instructions (corroborating) | 180 |  |
| ISO_IEC_42001:A.8.3 | Reporting to outside parties | organisational | attestation: ISO_IEC_42001:A.8.3 | 365 |  |
| ISO_IEC_42001:A.8.4 | Telling others about incidents | hybrid | attestation: ISO_IEC_42001:A.8.4; artifact: incident_notification_template (corroborating) | 365 |  |
| ISO_IEC_42001:A.8.5 | Information for stakeholders | hybrid | attestation: ISO_IEC_42001:A.8.5; artifact: model_card (corroborating) | 365 |  |
| ISO_IEC_42001:A.9.2 | Responsible use process | hybrid | attestation: ISO_IEC_42001:A.9.2; artifact: human_oversight_construct (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42001:A.9.3 | Goals for responsible use | hybrid | attestation: ISO_IEC_42001:A.9.3; artifact: objectives_record (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42001:A.9.4 | Intended-use boundaries | hybrid | attestation: ISO_IEC_42001:A.9.4; artifact: deployer_instructions (corroborating) | 365 |  |
| ISO_IEC_42001:A.10.2 | Assigning responsibilities | organisational | attestation: ISO_IEC_42001:A.10.2 | 365 |  |
| ISO_IEC_42001:A.10.3 | Supplier management | hybrid | attestation: ISO_IEC_42001:A.10.3; artifact: vendor_register (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42001:A.10.4 | Customer obligations | organisational | attestation: ISO_IEC_42001:A.10.4 | 365 |  |
<!-- rows:end -->

## Scaffolds

Starting documents are written into the repository on request: a management-system scope statement, an AI policy, an objectives record and a statement of applicability. Templates cover data records, lifecycle evidence and management-system records, and an impact assessment section. The impact assessment scaffold is shared with the other packs of the `ai_lifecycle` family. They have `_fill in_` placeholders and are drafts, not legal advice.

From 0.17.0 it also writes a risk register (`docs/risk-register.md`), instructions for use (`docs/instructions-for-use.md`) and a human oversight record (`docs/human_oversight.md`). An unfilled one does not count as evidence.

## Timeline

This pack has no timeline: a standard without legal application dates.

## Run it

`ISO_IEC_42001` is an `evaluated` pack: its rows are decided from your repository and your manifest. That is not a certification. To see where a system stands, name the pack with `--target` (it replaces the manifest's `compliance_targets` for that run) and read the gap report:

```sh
opencomplai gaps --manifest system-manifest.json --target ISO_IEC_42001
```

To assess it on every run, list it in the manifest instead:

```json
{
  "system_id": "loan-decision-model",
  "intended_purpose": "automated credit scoring for retail lending",
  "compliance_targets": ["EU_AI_ACT", "ISO_IEC_42001"]
}
```

`gaps` prints one row per requirement with its status, source, evidence and rationale, and exits `0`: it reports and never fails the build. On a repository with no evidence yet, a row that only a person can vouch for reads `Unverified`, and a row that looks for a file reads `Missing`. The rationale of a `Missing` row names the file or construct to add.

## What moves a row to Met

An attestation is your statement that a requirement is met, recorded as you write it under `framework_inputs.ISO_IEC_42001.attested`. Nothing checks it. For a row that also looks for a file in the repository (a `hybrid` row), the two together decide:

| You have | The row reads |
|---|---|
| Neither | `Missing` |
| An attestation, no usable file | `Partial` |
| A usable file, no attestation | `Partial` |
| Both | `Met` |

A row that only an attestation can decide (`organisational`) reads `Unverified` until you record one, then `Met`. A file does not count while it still holds `_fill in_` placeholders or lacks the content the check looks for. An attestation can carry `valid_until`; from the next day the row falls back.

Worked example, `ISO_IEC_42001:Clause 4.3` (Determining the scope of the AI management system):

1. `opencomplai scaffold ISO_IEC_42001 scope_statement` writes `docs/scope-statement.md`.
2. Replace every `_fill in_` with your own text: what the management system covers and what it leaves out.
3. Record the attestation in the manifest:

    ```json
    {
      "system_id": "loan-decision-model",
      "intended_purpose": "automated credit scoring for retail lending",
      "compliance_targets": ["EU_AI_ACT", "ISO_IEC_42001"],
      "framework_inputs": {
        "ISO_IEC_42001": {
          "attested": {
            "ISO_IEC_42001:Clause 4.3": {
              "statement": "Reviewed and approved by the system owner.",
              "attested_by": "Head of Compliance",
              "attested_at": "2026-12-01"
            }
          }
        }
      }
    }
    ```

4. Run `gaps` again. The row reads `Met`, and its rationale ends `Corroborated by docs/scope-statement.md (scope_statement).` With the attestation but no filled file it reads `Partial`, and the rationale says what is missing.

## Gate in CI

```sh
opencomplai check --manifest system-manifest.json --target ISO_IEC_42001 --gate ISO_IEC_42001 --gate-fail-on missing --scan --with-gaps --scan-mode ci
```

`--scan` runs the code scan and `--with-gaps` writes the per-row report into `compliance-artifact.json`. `--scan-mode ci` only sets the exit-code policy; it never scans. `check` also applies the EU AI Act gate, so `failed_controls` can list EU AI Act controls (for example `EU_AIA_ART6_HIGH_RISK`, see [Control codes](../concepts/control-codes.md)) next to the `ISO_IEC_42001:` ids. Run `opencomplai gaps --target ISO_IEC_42001` for the per-row detail and `opencomplai recommend` for next steps.

The command exits 1 and lists the requirement ids when a row at the chosen level is found.

## What stays attested and why

26 rows have no evidence a tool can read, and only a person can vouch for them. They are the rows where the evidence is a decision, a role, a meeting or a judgement rather than a file:

- Management-system clauses: 4.1, 4.2, 4.4, 5.1, 5.3, 6.1.1, 6.3, 7.1, 7.3, 7.4, 7.5, 8.1, 10.1 (context, interested parties, leadership, roles, planning of changes, resources, awareness, communication, documented information, operational control, improvement).
- Annex A controls: A.2.3, A.2.4, A.3.2, A.3.3, A.4.4, A.4.5, A.6.1.3, A.6.2.5, A.7.6, A.8.3, A.9.3, A.10.2, A.10.4 (policy alignment and review, roles and reporting of concerns, tooling and computing resources, deployment, data preparation, external reporting, responsible-use objectives, allocation of responsibilities and customers).

## Review status

Rows the external reviewer confirmed show an empty Review cell; the rest are flagged `mapping not yet reviewed`.

## Disclaimer

Evidence found gives Met, Partial or Missing, not a legal conclusion. This pack is not an audit, a certification or legal advice; ask a qualified lawyer about your own duties.
