# ISO/IEC 27001

## What it is

ISO/IEC 27001:2022 is a standard for an information security management system: the clauses a
management system has to run, and the Annex A security controls. Opencomplai carries it as the native
target `ISO_IEC_27001`, with 118 requirement rows. The standard's text is not reproduced here; each row
has an id and a note in this project's own words on the evidence we look for.

## Does it apply to you

Nothing in law applies it. It is voluntary unless a customer contract, a plan to seek a certificate or an
internal policy commits you to it. Four manifest answers shape the scope: whether you are committed to
it, control premises, develop software, and have staff beyond the founders. A row that does not fit your
answers is listed as excluded, with the reason, and is not scored.

## How rows are decided

Every row has an evidence class. Of the 118 rows, 0 are machine, 43 are hybrid and 75 are organisational.
So **43 of 118 requirements are checked from evidence** (a draft estimate; target 34, floor 28). A hybrid
row reads a file or code convention in your repository and also takes an attestation. An organisational
row takes an attestation only.

Each row ends as Met, Partial, Missing or Unverified. Evidence found gives Met, Partial or Missing; a row
with no evidence and no attestation reads Unverified.

## Requirements

The table is generated from `requirements.json` by `tools/packs/pack_doc.py`. A row marked
`mapping not yet reviewed` has a mapping that no reviewer has confirmed yet.

<!-- rows:start -->
| Requirement | Title | Evidence class | Sources | TTL days | Review |
| --- | --- | --- | --- | --- | --- |
| ISO_IEC_27001:Clause 4.1 | Understanding the organization and its context | organisational | attestation: ISO_IEC_27001:Clause 4.1 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 4.2 | Understanding the needs and expectations of interested parties | organisational | attestation: ISO_IEC_27001:Clause 4.2 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 4.3 | Determining the scope of the information security management system | hybrid | attestation: ISO_IEC_27001:Clause 4.3; artifact: scope_statement (corroborating) | 730 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 4.4 | Information security management system | organisational | attestation: ISO_IEC_27001:Clause 4.4 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 5.1 | Leadership and commitment | organisational | attestation: ISO_IEC_27001:Clause 5.1 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 5.2 | Policy | hybrid | attestation: ISO_IEC_27001:Clause 5.2; artifact: policy_information_security (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 5.3 | Organizational roles, responsibilities and authorities | organisational | attestation: ISO_IEC_27001:Clause 5.3 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 6.1.1 | General | organisational | attestation: ISO_IEC_27001:Clause 6.1.1 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 6.1.2 | Information security risk assessment | hybrid | attestation: ISO_IEC_27001:Clause 6.1.2; artifact: risk_register (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 6.1.3 | Information security risk treatment | hybrid | attestation: ISO_IEC_27001:Clause 6.1.3; artifact: iso_iec_27001.risk_treatment_plan (corroborating); artifact: iso_iec_27001.soa_annex_a (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 6.2 | Information security objectives and planning to achieve them | hybrid | attestation: ISO_IEC_27001:Clause 6.2; artifact: objectives_record (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 6.3 | Planning of changes | organisational | attestation: ISO_IEC_27001:Clause 6.3 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 7.1 | Resources | organisational | attestation: ISO_IEC_27001:Clause 7.1 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 7.2 | Competence | hybrid | attestation: ISO_IEC_27001:Clause 7.2; artifact: competence_training_record (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 7.3 | Awareness | organisational | attestation: ISO_IEC_27001:Clause 7.3 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 7.4 | Communication | organisational | attestation: ISO_IEC_27001:Clause 7.4 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 7.5 | Documented information | organisational | attestation: ISO_IEC_27001:Clause 7.5 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 8.1 | Operational planning and control | organisational | attestation: ISO_IEC_27001:Clause 8.1 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 8.2 | Information security risk assessment | hybrid | attestation: ISO_IEC_27001:Clause 8.2; artifact: risk_register (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 8.3 | Information security risk treatment | hybrid | attestation: ISO_IEC_27001:Clause 8.3; artifact: iso_iec_27001.risk_treatment_plan (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 9.1 | Monitoring, measurement, analysis and evaluation | organisational | attestation: ISO_IEC_27001:Clause 9.1 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 9.2 | Internal audit | hybrid | attestation: ISO_IEC_27001:Clause 9.2; artifact: internal_audit_report (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 9.3 | Management review | hybrid | attestation: ISO_IEC_27001:Clause 9.3; artifact: management_review_minutes (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 10.1 | Continual improvement | organisational | attestation: ISO_IEC_27001:Clause 10.1 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:Clause 10.2 | Nonconformity and corrective action | hybrid | attestation: ISO_IEC_27001:Clause 10.2; artifact: corrective_action_log (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.1 | Security policy set | hybrid | attestation: ISO_IEC_27001:A.5.1; artifact: policy_information_security (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.2 | Security roles and duties | organisational | attestation: ISO_IEC_27001:A.5.2 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.3 | Splitting conflicting duties | organisational | attestation: ISO_IEC_27001:A.5.3 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.4 | Management backing for security rules | organisational | attestation: ISO_IEC_27001:A.5.4 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.5 | Contacts with authorities | organisational | attestation: ISO_IEC_27001:A.5.5 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.6 | Contacts with security communities | organisational | attestation: ISO_IEC_27001:A.5.6 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.7 | Gathering threat information | organisational | attestation: ISO_IEC_27001:A.5.7 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.8 | Security in project work | organisational | attestation: ISO_IEC_27001:A.5.8 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.9 | Asset inventory | hybrid | attestation: ISO_IEC_27001:A.5.9; artifact: iso_iec_27001.asset_inventory (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.10 | Rules for using assets | hybrid | attestation: ISO_IEC_27001:A.5.10; artifact: policy_acceptable_use (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.11 | Handing assets back | organisational | attestation: ISO_IEC_27001:A.5.11 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.12 | Grading information by sensitivity | organisational | attestation: ISO_IEC_27001:A.5.12 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.13 | Marking information by grade | organisational | attestation: ISO_IEC_27001:A.5.13 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.14 | Moving information between parties | organisational | attestation: ISO_IEC_27001:A.5.14 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.15 | Access rules | hybrid | attestation: ISO_IEC_27001:A.5.15; artifact: policy_access_control (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.16 | Managing user identities | organisational | attestation: ISO_IEC_27001:A.5.16 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.17 | Secrets used to sign in | organisational | attestation: ISO_IEC_27001:A.5.17 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.18 | Granting and removing access | organisational | attestation: ISO_IEC_27001:A.5.18 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.19 | Security in supplier relationships | hybrid | attestation: ISO_IEC_27001:A.5.19; artifact: policy_supplier (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.20 | Security terms in supplier contracts | hybrid | attestation: ISO_IEC_27001:A.5.20; artifact: contract_checklist (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.21 | Security across the technology supply chain | hybrid | attestation: ISO_IEC_27001:A.5.21; artifact: ai_supply_chain_pins (corroborating); artifact: vendor_register (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.22 | Supplier service oversight and change control | hybrid | attestation: ISO_IEC_27001:A.5.22; artifact: vendor_register (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.23 | Security when using cloud services | hybrid | attestation: ISO_IEC_27001:A.5.23; artifact: exit_plan (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.24 | Incident handling plan and readiness | hybrid | attestation: ISO_IEC_27001:A.5.24; artifact: incident_response_plan (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.25 | Triage of security events | organisational | attestation: ISO_IEC_27001:A.5.25 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.26 | Incident response actions | hybrid | attestation: ISO_IEC_27001:A.5.26; artifact: incident_response_plan (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.27 | Lessons from security incidents | hybrid | attestation: ISO_IEC_27001:A.5.27; artifact: corrective_action_log (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.28 | Gathering evidence | organisational | attestation: ISO_IEC_27001:A.5.28 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.29 | Keeping security up during disruption | hybrid | attestation: ISO_IEC_27001:A.5.29; artifact: continuity_plan (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.30 | Technology readiness for continuity | hybrid | attestation: ISO_IEC_27001:A.5.30; artifact: continuity_plan (corroborating); artifact: restore_test_report (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.31 | Legal and contractual duties | organisational | attestation: ISO_IEC_27001:A.5.31 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.32 | Intellectual property | organisational | attestation: ISO_IEC_27001:A.5.32 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.33 | Safeguarding records | organisational | attestation: ISO_IEC_27001:A.5.33 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.34 | Personal data privacy protection | hybrid | attestation: ISO_IEC_27001:A.5.34; artifact: record_of_processing (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.35 | Independent review of the security programme | hybrid | attestation: ISO_IEC_27001:A.5.35; artifact: internal_audit_report (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.36 | Checking adherence to security rules | organisational | attestation: ISO_IEC_27001:A.5.36 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.5.37 | Written operating procedures | hybrid | attestation: ISO_IEC_27001:A.5.37; artifact: iso_iec_27001.operating_procedures (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.6.1 | Background checks on staff | organisational | attestation: ISO_IEC_27001:A.6.1 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.6.2 | Employment terms | organisational | attestation: ISO_IEC_27001:A.6.2 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.6.3 | Security awareness and training | hybrid | attestation: ISO_IEC_27001:A.6.3; artifact: competence_training_record (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.6.4 | Disciplinary steps | organisational | attestation: ISO_IEC_27001:A.6.4 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.6.5 | Duties after leaving or changing role | organisational | attestation: ISO_IEC_27001:A.6.5 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.6.6 | Confidentiality agreements | organisational | attestation: ISO_IEC_27001:A.6.6 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.6.7 | Working remotely | organisational | attestation: ISO_IEC_27001:A.6.7 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.6.8 | Staff reporting of security events | hybrid | attestation: ISO_IEC_27001:A.6.8; artifact: incident_response_plan (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.7.1 | Site perimeters | organisational | attestation: ISO_IEC_27001:A.7.1 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.7.2 | Controlled entry | organisational | attestation: ISO_IEC_27001:A.7.2 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.7.3 | Protecting offices and rooms | organisational | attestation: ISO_IEC_27001:A.7.3 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.7.4 | Watching physical premises | organisational | attestation: ISO_IEC_27001:A.7.4 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.7.5 | Guarding against fire, flood and similar threats | organisational | attestation: ISO_IEC_27001:A.7.5 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.7.6 | Working in secure zones | organisational | attestation: ISO_IEC_27001:A.7.6 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.7.7 | Tidy desk and locked screen | organisational | attestation: ISO_IEC_27001:A.7.7 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.7.8 | Placing and protecting equipment | organisational | attestation: ISO_IEC_27001:A.7.8 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.7.9 | Assets taken off site | organisational | attestation: ISO_IEC_27001:A.7.9 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.7.10 | Media handling | organisational | attestation: ISO_IEC_27001:A.7.10 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.7.11 | Power and utilities | organisational | attestation: ISO_IEC_27001:A.7.11 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.7.12 | Cable protection | organisational | attestation: ISO_IEC_27001:A.7.12 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.7.13 | Equipment upkeep | organisational | attestation: ISO_IEC_27001:A.7.13 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.7.14 | Safe equipment disposal or reuse | organisational | attestation: ISO_IEC_27001:A.7.14 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.1 | Laptops and other endpoints | organisational | attestation: ISO_IEC_27001:A.8.1 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.2 | Elevated access rights | organisational | attestation: ISO_IEC_27001:A.8.2 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.3 | Restricting access to information | organisational | attestation: ISO_IEC_27001:A.8.3 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.4 | Source code access | hybrid | attestation: ISO_IEC_27001:A.8.4; artifact: code_review_rules (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.5 | Secure sign-in | organisational | attestation: ISO_IEC_27001:A.8.5 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.6 | Capacity planning | organisational | attestation: ISO_IEC_27001:A.8.6 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.7 | Malware protection | organisational | attestation: ISO_IEC_27001:A.8.7 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.8 | Vulnerability handling | hybrid | attestation: ISO_IEC_27001:A.8.8; artifact: vulnerability_handling_policy (corroborating); artifact: dependency_update_config (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.9 | Configuration baselines | hybrid | attestation: ISO_IEC_27001:A.8.9; artifact: iac_definitions (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.10 | Deleting information | organisational | attestation: ISO_IEC_27001:A.8.10 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.11 | Masking sensitive data | organisational | attestation: ISO_IEC_27001:A.8.11 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.12 | Preventing data leaks | hybrid | attestation: ISO_IEC_27001:A.8.12; artifact: secret_scanning_config (corroborating) | 90 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.13 | Backups | hybrid | attestation: ISO_IEC_27001:A.8.13; artifact: policy_backup (corroborating); artifact: restore_test_report (corroborating) | 180 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.14 | Redundant processing capacity | organisational | attestation: ISO_IEC_27001:A.8.14 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.15 | Event logs | hybrid | attestation: ISO_IEC_27001:A.8.15; artifact: event_log_evidence (corroborating) | 90 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.16 | Activity monitoring | hybrid | attestation: ISO_IEC_27001:A.8.16; artifact: event_log_evidence (corroborating) | 90 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.17 | Time synchronisation | organisational | attestation: ISO_IEC_27001:A.8.17 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.18 | Powerful utility programs | organisational | attestation: ISO_IEC_27001:A.8.18 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.19 | Installing software on live systems | organisational | attestation: ISO_IEC_27001:A.8.19 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.20 | Network protection | organisational | attestation: ISO_IEC_27001:A.8.20 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.21 | Network service protection | organisational | attestation: ISO_IEC_27001:A.8.21 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.22 | Network segmentation | organisational | attestation: ISO_IEC_27001:A.8.22 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.23 | Web content filtering | organisational | attestation: ISO_IEC_27001:A.8.23 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.24 | Cryptography use | hybrid | attestation: ISO_IEC_27001:A.8.24; artifact: policy_cryptography (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.25 | Secure software lifecycle | hybrid | attestation: ISO_IEC_27001:A.8.25; artifact: ci_test_workflow (corroborating); artifact: code_review_rules (corroborating) | 180 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.26 | Security needs of applications | organisational | attestation: ISO_IEC_27001:A.8.26 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.27 | Security-minded system design | organisational | attestation: ISO_IEC_27001:A.8.27 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.28 | Secure coding practice | hybrid | attestation: ISO_IEC_27001:A.8.28; artifact: sast_config (corroborating); artifact: secret_scanning_config (corroborating) | 90 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.29 | Security testing before release | hybrid | attestation: ISO_IEC_27001:A.8.29; artifact: ci_test_workflow (corroborating); artifact: sast_config (corroborating) | 180 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.30 | Outsourced software development | organisational | attestation: ISO_IEC_27001:A.8.30 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.31 | Separate development, test and live environments | hybrid | attestation: ISO_IEC_27001:A.8.31; artifact: iac_definitions (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.32 | Change control | hybrid | attestation: ISO_IEC_27001:A.8.32; artifact: policy_change_management (corroborating); artifact: code_review_rules (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.33 | Test data handling | organisational | attestation: ISO_IEC_27001:A.8.33 | 365 | mapping not yet reviewed |
| ISO_IEC_27001:A.8.34 | Protecting systems during audit tests | organisational | attestation: ISO_IEC_27001:A.8.34 | 365 | mapping not yet reviewed |
<!-- rows:end -->

## Scaffolds

`opencomplai scaffold` writes three starting documents: a statement of applicability, an information
security policy set and a risk treatment plan. A scaffold is a prompt to fill in. An unfilled scaffold
does not count as evidence.

From 0.17.0 it also writes a risk register (`docs/risk-register.md`). An unfilled one does not count as evidence.

## Timeline

None. This is a standard without legal application dates.

## Run it

`ISO_IEC_27001` is an `evaluated` pack: its rows are decided from your repository and your manifest. That is not a certification. To see where a system stands, name the pack with `--target` (it replaces the manifest's `compliance_targets` for that run) and read the gap report:

```sh
opencomplai gaps --manifest system-manifest.json --target ISO_IEC_27001
```

To assess it on every run, list it in the manifest instead:

```json
{
  "system_id": "loan-decision-model",
  "intended_purpose": "automated credit scoring for retail lending",
  "compliance_targets": ["EU_AI_ACT", "ISO_IEC_27001"]
}
```

`gaps` prints one row per requirement with its status, source, evidence and rationale, and exits `0`: it reports and never fails the build. On a repository with no evidence yet, a row that only a person can vouch for reads `Unverified`, and a row that looks for a file reads `Missing`. The rationale of a `Missing` row names the file or construct to add.

## What moves a row to Met

An attestation is your statement that a requirement is met, recorded as you write it under `framework_inputs.ISO_IEC_27001.attested`. Nothing checks it. For a row that also looks for a file in the repository (a `hybrid` row), the two together decide:

| You have | The row reads |
|---|---|
| Neither | `Missing` |
| An attestation, no usable file | `Partial` |
| A usable file, no attestation | `Partial` |
| Both | `Met` |

A row that only an attestation can decide (`organisational`) reads `Unverified` until you record one, then `Met`. A file does not count while it still holds `_fill in_` placeholders or lacks the content the check looks for. An attestation can carry `valid_until`; from the next day the row falls back.

Worked example, `ISO_IEC_27001:Clause 8.3` (Information security risk treatment):

1. `opencomplai scaffold ISO_IEC_27001 risk_treatment_plan` writes `docs/isms/risk-treatment-plan.md`.
2. Replace every `_fill in_` with real text. The check looks for a risk, a treatment decision (reduce, mitigate, accept, transfer or avoid), an owner and a due date in the body of the file.
3. Record the attestation in the manifest:

    ```json
    {
      "system_id": "loan-decision-model",
      "intended_purpose": "automated credit scoring for retail lending",
      "compliance_targets": ["EU_AI_ACT", "ISO_IEC_27001"],
      "framework_inputs": {
        "ISO_IEC_27001": {
          "attested": {
            "ISO_IEC_27001:Clause 8.3": {
              "statement": "Reviewed and approved by the system owner.",
              "attested_by": "Head of Compliance",
              "attested_at": "2026-12-01"
            }
          }
        }
      }
    }
    ```

4. Run `gaps` again. The row reads `Met`, and its rationale ends `Corroborated by docs/isms/risk-treatment-plan.md (iso_iec_27001.risk_treatment_plan).` With the attestation but no filled file it reads `Partial`, and the rationale says what is missing.

## Gate in CI

```sh
opencomplai check --manifest system-manifest.json --target ISO_IEC_27001 --gate ISO_IEC_27001 --gate-fail-on missing --scan --with-gaps --scan-mode ci
```

`--scan` runs the code scan and `--with-gaps` writes the per-row report into `compliance-artifact.json`. `--scan-mode ci` only sets the exit-code policy; it never scans. `check` also applies the EU AI Act gate, so `failed_controls` can list EU AI Act controls (for example `EU_AIA_ART6_HIGH_RISK`, see [Control codes](../concepts/control-codes.md)) next to the `ISO_IEC_27001:` ids. Run `opencomplai gaps --target ISO_IEC_27001` for the per-row detail and `opencomplai recommend` for next steps.

The command exits 1 when any in-scope row is Missing, and lists the requirement ids.

## What stays attested and why

The organisational rows, and the human half of the hybrid rows, stay attested: they concern decisions,
reviews and records that a repository scan cannot see. Access, identity and device rows wait for
integrations that are not part of this release, so they stay attested until then.

## Review status

The pack status is `evaluated`, set by the parity check. Every mapping is still flagged
`mapping not yet reviewed`; no flag has been cleared.

## Disclaimer

This page and the pack describe what evidence the tool found. They are not a certification, a legal
assessment or a statement that your organisation meets the standard.
