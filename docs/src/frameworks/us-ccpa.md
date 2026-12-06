# California CCPA and CPRA (beta)

!!! warning "Beta, pending review"
    `US_CCPA` is a beta pack. Its row titles, notes and links are this project's own drafts and have not been reviewed
    by a lawyer. Nothing here is an audit, a certification or a legal assessment, and a passing result does not mean a
    business meets California law.

## What it is

New in 0.18.0, as a beta pack.

The California Consumer Privacy Act (CCPA), as amended by the California Privacy Rights Act (CPRA, Proposition 24),
sits in the Civil Code from section 1798.100. The California Privacy Protection Agency (CPPA) publishes the current
statute text, effective 1 January 2026, and the consolidated regulations in Title 11 of the California Code of
Regulations, sections 7000 and following, also effective 1 January 2026. Both are listed at
<https://cppa.ca.gov/regulations/>; the statute is also codified at
<https://leginfo.legislature.ca.gov/faces/codes_displayText.xhtml?lawCode=CIV&division=3.&title=1.81.5.&part=4.&chapter=&article=>.

This pack models the business duties and consumer rights that bear on an AI system that processes the personal
information of California consumers: notice at collection and the privacy policy, limits on collection, use and
retention, sensitive personal information, opt-out of sale or sharing, requests to delete, correct and know, contracts
with service providers, contractors and third parties, security, and the cybersecurity audit. It has 22 rows with short
titles and notes of this project's own, each citing its statute section, its regulation section or both. It does not
reproduce the law. Read it at the links above.

The rows for automated decisionmaking technology (ADMT) and risk assessments are not repeated here: the
[California ADMT regulations](us-ccpa-admt.md) pack (`US_CCPA_ADMT`) holds them. Run both for an AI system that
makes significant decisions about consumers.

Not modelled: whether the business is covered at all (the thresholds in section 1798.140), the exemptions in section
1798.145, data brokers and the Delete Act, financial incentives, the rules for insurance companies, the rights of
minors beyond opt-in to sale, and other California AI laws and rules. They were not read for this pack. Check each
before relying on this page.

## Does it apply to you

Only if you are a business the CCPA covers and you collect the personal information of California consumers. The pack
has no applicability questions: an unattested row reads Unverified or Missing, so record an attestation that says why a
row does not apply, for example that you never sell or share personal information.

## How rows are decided

Every row takes an attestation: a statement from a person that the duty is met. Eleven rows also look for evidence the
engine already gathers, so a statement without evidence reads Partial rather than Met:

- **Notice at collection and privacy policy** read a privacy notice.
- **Necessary and proportionate** reads the necessity section of a data protection impact assessment, a record of
  processing and, when you supply a scan report, the personal data flow scan (`pii_dataflow`).
- **Requests to delete, correct and know, and request methods and times** read a data subject request procedure.
- **Training** reads a training record.
- **Service provider and contractor contracts** read a processor register and a contract checklist.
- **Reasonable security** reads a security policy, an access control policy and the data leakage evaluator
  (`EVAL_DATA_LEAKAGE_V1`) when you supply an eval sample set.
- **Breach readiness** reads an incident response plan and a breach register.

These probes check what a document says. The 11 other rows have no evidence the tool can read and take an attestation
only: retention periods, sensitive personal information, opt-out of sale or sharing and of preference signals, opt-in
for under-16s, verification, request records, third-party contracts, the cybersecurity audit, no retaliation, and the
design of request and consent flows. They read Unverified until you attest. The rows on consumer-facing controls need
the live product, which no repository file shows.

## Requirements

<!-- rows:start -->
| Requirement | Title | Evidence class | Sources | TTL days | Review |
| --- | --- | --- | --- | --- | --- |
| US_CCPA:1798.100(a), 7012 | Notice at collection | hybrid | attestation: US_CCPA:1798.100(a), 7012; artifact: privacy_notice (corroborating) | 180 | mapping not yet reviewed |
| US_CCPA:7011 | Privacy policy | hybrid | attestation: US_CCPA:7011; artifact: privacy_notice (corroborating) | 180 | mapping not yet reviewed |
| US_CCPA:1798.100(c), 7002 | Collection and use necessary and proportionate | hybrid | attestation: US_CCPA:1798.100(c), 7002; artifact: gdpr.dpia#necessity (corroborating); artifact: record_of_processing (corroborating); scan: pii_dataflow (corroborating) | 365 | mapping not yet reviewed |
| US_CCPA:1798.100(a)(3) | Retention periods disclosed and kept to | organisational | attestation: US_CCPA:1798.100(a)(3) | 365 | mapping not yet reviewed |
| US_CCPA:1798.121, 7027 | Sensitive personal information limited | organisational | attestation: US_CCPA:1798.121, 7027 | 365 | mapping not yet reviewed |
| US_CCPA:1798.120, 7013, 7026 | Opt-out of sale or sharing | organisational | attestation: US_CCPA:1798.120, 7013, 7026 | 180 | mapping not yet reviewed |
| US_CCPA:7025 | Opt-out preference signals honoured | organisational | attestation: US_CCPA:7025 | 180 | mapping not yet reviewed |
| US_CCPA:1798.120(c), 7070-7072 | Opt-in for consumers under 16 | organisational | attestation: US_CCPA:1798.120(c), 7070-7072 | 180 | mapping not yet reviewed |
| US_CCPA:1798.105, 7022 | Requests to delete | hybrid | attestation: US_CCPA:1798.105, 7022; artifact: data_subject_request_procedure (corroborating) | 180 | mapping not yet reviewed |
| US_CCPA:1798.106, 7023 | Requests to correct | hybrid | attestation: US_CCPA:1798.106, 7023; artifact: data_subject_request_procedure (corroborating) | 180 | mapping not yet reviewed |
| US_CCPA:1798.110, 1798.115, 7024 | Requests to know | hybrid | attestation: US_CCPA:1798.110, 1798.115, 7024; artifact: data_subject_request_procedure (corroborating) | 180 | mapping not yet reviewed |
| US_CCPA:1798.130, 7020, 7021 | Request methods and response times | hybrid | attestation: US_CCPA:1798.130, 7020, 7021; artifact: data_subject_request_procedure (corroborating) | 180 | mapping not yet reviewed |
| US_CCPA:7060-7063 | Verification and authorised agents | organisational | attestation: US_CCPA:7060-7063 | 180 | mapping not yet reviewed |
| US_CCPA:7101 | Request records kept for 24 months | organisational | attestation: US_CCPA:7101 | 365 | mapping not yet reviewed |
| US_CCPA:7100 | Training for staff who handle requests | hybrid | attestation: US_CCPA:7100; artifact: competence_training_record (corroborating) | 365 | mapping not yet reviewed |
| US_CCPA:1798.100(d), 7051 | Service provider and contractor contracts | hybrid | attestation: US_CCPA:1798.100(d), 7051; artifact: processor_register (corroborating); artifact: contract_checklist (corroborating) | 730 | mapping not yet reviewed |
| US_CCPA:1798.100(d), 7053 | Third-party contracts | organisational | attestation: US_CCPA:1798.100(d), 7053 | 730 | mapping not yet reviewed |
| US_CCPA:1798.100(e) | Reasonable security procedures and practices | hybrid | attestation: US_CCPA:1798.100(e); artifact: security_policy_file (corroborating); artifact: policy_access_control (corroborating); evaluator: EVAL_DATA_LEAKAGE_V1 (corroborating) | 365 | mapping not yet reviewed |
| US_CCPA:1798.150 | Breach readiness | hybrid | attestation: US_CCPA:1798.150; artifact: incident_response_plan (corroborating); artifact: breach_register (corroborating) | 365 | mapping not yet reviewed |
| US_CCPA:7120-7121 | Cybersecurity audit | organisational | attestation: US_CCPA:7120-7121 | 365 | mapping not yet reviewed |
| US_CCPA:1798.125, 7080 | No retaliation for exercising rights | organisational | attestation: US_CCPA:1798.125, 7080 | 730 | mapping not yet reviewed |
| US_CCPA:7004 | Request and consent methods easy and symmetric | organisational | attestation: US_CCPA:7004 | 180 | mapping not yet reviewed |
<!-- rows:end -->

## Timeline

Dates and periods come from the CPPA's statute and regulation pages; each entry is marked `mapping not yet reviewed`.
Most rows describe duties already in force; the table lists only the dates that the text itself sets.

| Entry | Period |
|---|---|
| The CPRA amendments apply | From 1 January 2023 |
| First cybersecurity audit report, 2026 revenue over $100 million, 7121(a)(1) | From 1 April 2028 |
| First cybersecurity audit report, 2027 revenue of $50 million to $100 million, 7121(a)(2) | From 1 April 2029 |
| First cybersecurity audit report, 2028 revenue under $50 million, 7121(a)(3) | From 1 April 2030 |

## Gate in CI

```sh
opencomplai check --target US_CCPA --gate US_CCPA --gate-fail-on missing --repo-root .
```

The gate exits 1 when a row reads Missing. A repository with no evidence fails the 11 evidence-backed rows until the
evidence exists; an attestation lifts a row to Partial or Met as described above.

## Attesting

```json
{
  "compliance_targets": ["US_CCPA"],
  "framework_inputs": {
    "US_CCPA": {
      "attested": {
        "US_CCPA:1798.100(a)(3)": {
          "statement": "Each category of personal information has a retention period in the retention schedule, reviewed yearly.",
          "attested_by": "Head of Compliance",
          "attested_at": "2026-11-30"
        }
      }
    }
  }
}
```

## Review status

Every row is flagged `mapping not yet reviewed`. The EU AI Act article links are this project's own, at low
confidence. A link says two requirements cover related ground; it is not a claim that meeting one meets the other.

## Disclaimer

This page describes what the tool checks. It is not an audit, certification or legal assessment. Counts are draft
estimates.
