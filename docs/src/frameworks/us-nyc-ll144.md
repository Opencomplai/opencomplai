# NYC Local Law 144 (beta)

!!! warning "Beta, pending review"
    `US_NYC_LL144` is a beta pack. Its row titles, notes and links are this project's own drafts and have not been
    reviewed by a lawyer. Nothing here is an audit, a certification or a legal assessment, and a passing result does
    not mean a tool meets New York City law.

## What it is

New in 0.18.0, as a beta pack.

Local Law 144 of 2021 (New York City Administrative Code, section 20-870 and following) bars an employer or employment
agency from using an automated employment decision tool (AEDT) on candidates or employees in the city unless the tool
had a bias audit within the past year, a summary of the audit is public, and the required notices were given. The
Department of Consumer and Worker Protection (DCWP) wrote the rule, 6 RCNY sections 5-300 to 5-304 (Subchapter T of
Chapter 5 of Title 6), adopted in April 2023. The Law took effect on 1 January 2023 and DCWP enforcement, with the rule,
began on 5 July 2023.

The pack carries eight rows with short titles and notes of this project's own, each citing the rule section it relates
to: the AEDT scoping decision, the yearly bias audit and the auditor's independence, the rate and impact-ratio
calculations, the audit data, the published summary, the notice to candidates and employees, and the information about
data on request. It does not reproduce the rule. Read it at
<https://rules.cityofnewyork.us/rule/automated-employment-decision-tools-updated/> and the DCWP FAQ at
<https://www.nyc.gov/assets/dca/downloads/pdf/about/DCWP-AEDT-FAQ.pdf>. No amendment to the Law was found in the sources
read on 30 November 2026.

## Does it apply to you

Only if you are an employer or employment agency using a tool in the city: the job is in an office in the city, or is
fully remote but tied to an office there, or the agency is in the city. The tool must use machine learning, statistical
modelling, data analytics or AI to produce a score, tag, classification or ranking that substantially assists or
replaces discretionary decisions. The pack has no applicability questions, so row 5-300 scope asks you to record that
decision. The employer is responsible for the audit, not the vendor, though a vendor may commission one.

## How rows are decided

Every row takes an attestation: a statement from a person that the duty is met. Four rows also look for evidence the
engine already gathers, so a statement without evidence reads Partial rather than Met:

- **Rates and impact ratios** (5-301(b)) reads the bias evaluator (`EVAL_BIAS_FAIRNESS_V1`) when you supply an eval
  sample set, and an evaluation report. The evaluator measures group disparity on your own labelled data. It is a
  self-check, not the independent bias audit the rule requires, and a failed result lowers an attested row to Partial.
- **Audit data** (5-302) reads a data provenance sheet.
- **Notice** (5-304(a)-(c)) reads an AI disclosure file.
- **Data information** (5-304(d)) reads a data subject request procedure.

Only the evaluation report, provenance sheet and request procedure probes check what a document says. The disclosure
probe looks for a file only, so the notice row stays Partial at most. The four other rows have no evidence the tool can
read and take an attestation only: scoping, the audit's date, the auditor's independence and the published summary.
They read Unverified until you attest.

## Requirements

<!-- rows:start -->
| Requirement | Title | Evidence class | Sources | TTL days | Review |
| --- | --- | --- | --- | --- | --- |
| US_NYC_LL144:5-300 scope | Automated employment decision tool scoping | organisational | attestation: US_NYC_LL144:5-300 scope | 365 | mapping not yet reviewed |
| US_NYC_LL144:5-301(a) | Bias audit within the last year | organisational | attestation: US_NYC_LL144:5-301(a) | 365 | mapping not yet reviewed |
| US_NYC_LL144:5-300 auditor | Independent auditor | organisational | attestation: US_NYC_LL144:5-300 auditor | 365 | mapping not yet reviewed |
| US_NYC_LL144:5-301(b) | Selection or scoring rates and impact ratios | hybrid | attestation: US_NYC_LL144:5-301(b); evaluator: EVAL_BIAS_FAIRNESS_V1 (corroborating); artifact: evaluation_evidence (corroborating) | 180 | mapping not yet reviewed |
| US_NYC_LL144:5-302 | Source of the audit data | hybrid | attestation: US_NYC_LL144:5-302; artifact: data_provenance_sheet (corroborating) | 365 | mapping not yet reviewed |
| US_NYC_LL144:5-303 | Published audit summary | organisational | attestation: US_NYC_LL144:5-303 | 180 | mapping not yet reviewed |
| US_NYC_LL144:5-304(a)-(c) | Notice to candidates and employees | hybrid | attestation: US_NYC_LL144:5-304(a)-(c); artifact: transparency_notice_evidence (corroborating) | 180 | mapping not yet reviewed |
| US_NYC_LL144:5-304(d) | Data type, source and retention information | hybrid | attestation: US_NYC_LL144:5-304(d); artifact: data_subject_request_procedure (corroborating) | 180 | mapping not yet reviewed |
<!-- rows:end -->

## Timeline

Dates and periods come from the DCWP rule notice and FAQ; each entry is marked `mapping not yet reviewed`.

| Entry | Period |
|---|---|
| Local Law 144 of 2021 takes effect | From 1 January 2023 |
| DCWP enforcement and the rule begin | From 5 July 2023 |
| Bias audit no more than a year old, 5-301(a) | At most 1 year since the latest bias audit |
| Audit summary stays posted, 5-303(c) | At least 6 months after the latest use of the tool |
| Notice before use, 5-304(b) and (c) | At least 10 business days before use of the tool |
| Answer to a written request for data information, 5-304(d) | Within 30 days of a written request |

## Gate in CI

```sh
opencomplai check --target US_NYC_LL144 --gate US_NYC_LL144 --gate-fail-on missing --repo-root .
```

The gate exits 1 when a row reads Missing. A repository with no evidence fails the four evidence-backed rows until the
evidence exists; an attestation lifts a row to Partial or Met as described above.

## Attesting

```json
{
  "compliance_targets": ["US_NYC_LL144"],
  "framework_inputs": {
    "US_NYC_LL144": {
      "attested": {
        "US_NYC_LL144:5-301(a)": {
          "statement": "An independent auditor completed the bias audit of the resume screener on 1 October 2026.",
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
