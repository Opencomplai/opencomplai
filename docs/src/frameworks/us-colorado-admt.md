# Colorado ADMT Act (beta)

!!! warning "Beta, pending review"
    `US_COLORADO_ADMT` is a beta pack. Its row titles, notes and links are this project's own drafts and have not
    been reviewed by a lawyer. Nothing here is an audit, a certification or a legal assessment, and a passing result
    does not mean a system complies with Colorado law.

## What it is

New in 0.18.0, as a beta pack.

Colorado's automated decision-making technology (ADMT) law is Part 17 of Article 1 of Title 6 of the Colorado Revised
Statutes, sections 6-1-1701 to 6-1-1709. It was first enacted in 2024 as the Colorado AI Act (SB24-205) and its date was
later moved to 30 June 2026 (SB25B-004). In 2026 the General Assembly repealed and reenacted the Part as SB26-189
(Chapter 131 of the 2026 Session Laws), signed on 14 May 2026. The 2024 duty of care, annual impact assessments and risk
management program are gone. What remains is notice, documentation, explanation after an adverse outcome, correction
and human review for a "covered ADMT" used to materially influence a "consequential decision" about a consumer in
education, employment, residential real estate, financial or lending services, insurance, health care or essential
government services.

The Act takes effect on 1 January 2027 and applies to consequential decisions made on or after that date (SB26-189,
section 5). The Attorney General enforces it under the Colorado Consumer Protection Act, with a 60-day cure period
before an action in most cases, and there is no new private right of action. The bill is at
<https://leg.colorado.gov/bills/sb26-189>. This pack carries ten rows with short titles and notes of this project's
own, each citing the section it relates to. It does not reproduce the statute: read it at the link above.

Not modelled: the Attorney General's rules (4 CCR 904-6, adopted on 19 November 2026, in effect from 14 January
2027; their detail is not modelled) and the separate chatbot law passed in the same session. The sources read for this page did not
settle whether a reported federal court challenge to the 2024 text, not checked against the court docket, affects the
2026 Act; check it before relying on the date.

## Does it apply to you

Only if your system is a covered ADMT that you develop or deploy in Colorado for a consequential decision. The pack has
no applicability questions, so row 6-1-1701 asks you to record that scoping decision. Several exemptions exist, for
example for insurers that follow Colorado insurance rules, HIPAA covered entities for most duties, and FDA-overseen
medical devices (6-1-1708). Do not target the pack for a system that makes no such decision.

## How rows are decided

Every row takes an attestation: a statement from a person that the duty is met. Five rows also look for evidence the
engine already gathers, so a statement without evidence reads Partial rather than Met:

- **Developer documentation** (6-1-1702(1)) reads the model card and the instructions for use.
- **Records** (6-1-1703) reads a deployer use log.
- **Notice** (6-1-1704(1)) reads an AI disclosure file.
- **Data access and correction** (6-1-1705(1)(a)(I)) reads a data subject request procedure.
- **Human review** (6-1-1705(1)(a)(II)) reads a human oversight document.

A file that exists shows that a document was written, not that the notice was shown at the point of interaction or that
a reviewer is trained. Only the model card, instructions for use and request procedure probes check what a document
says, so only rows 6-1-1702(1) and 6-1-1705(1)(a)(I) can reach Met; the use log, disclosure and oversight probes look
for a file only, and those rows stay Partial at most. The five other rows have no evidence the tool can read and take an attestation only: scoping,
notice of material updates, the 30-day explanation, accessible notices and contract terms. They read Unverified until
you attest.

## Requirements

<!-- rows:start -->
| Requirement | Title | Evidence class | Sources | TTL days | Review |
| --- | --- | --- | --- | --- | --- |
| US_COLORADO_ADMT:6-1-1701 | Covered ADMT and consequential decision scoping | organisational | attestation: US_COLORADO_ADMT:6-1-1701 | 365 | mapping not yet reviewed |
| US_COLORADO_ADMT:6-1-1702(1) | Developer documentation for deployers | hybrid | attestation: US_COLORADO_ADMT:6-1-1702(1); artifact: model_card (corroborating); artifact: deployer_instructions (corroborating) | 180 | mapping not yet reviewed |
| US_COLORADO_ADMT:6-1-1702(2) | Developer notice of material updates | organisational | attestation: US_COLORADO_ADMT:6-1-1702(2) | 180 | mapping not yet reviewed |
| US_COLORADO_ADMT:6-1-1703 | Three-year compliance records | hybrid | attestation: US_COLORADO_ADMT:6-1-1703; artifact: deployer_use_records (corroborating) | 365 | mapping not yet reviewed |
| US_COLORADO_ADMT:6-1-1704(1) | Notice before use in a consequential decision | hybrid | attestation: US_COLORADO_ADMT:6-1-1704(1); artifact: transparency_notice_evidence (corroborating) | 180 | mapping not yet reviewed |
| US_COLORADO_ADMT:6-1-1704(3) | Explanation after an adverse outcome | organisational | attestation: US_COLORADO_ADMT:6-1-1704(3) | 90 | mapping not yet reviewed |
| US_COLORADO_ADMT:6-1-1704(8) | Accessible notices and disclosures | organisational | attestation: US_COLORADO_ADMT:6-1-1704(8) | 365 | mapping not yet reviewed |
| US_COLORADO_ADMT:6-1-1705(1)(a)(I) | Personal data access and correction route | hybrid | attestation: US_COLORADO_ADMT:6-1-1705(1)(a)(I); artifact: data_subject_request_procedure (corroborating) | 180 | mapping not yet reviewed |
| US_COLORADO_ADMT:6-1-1705(1)(a)(II) | Human review and reconsideration of an adverse outcome | hybrid | attestation: US_COLORADO_ADMT:6-1-1705(1)(a)(II); artifact: human_oversight_construct (corroborating) | 180 | mapping not yet reviewed |
| US_COLORADO_ADMT:6-1-1707 | Liability and indemnity between developer and deployer | organisational | attestation: US_COLORADO_ADMT:6-1-1707 | 365 | mapping not yet reviewed |
<!-- rows:end -->

## Timeline

Dates come from the signed act; each entry is marked `mapping not yet reviewed`.

| Entry | Period |
|---|---|
| The Act takes effect and applies to consequential decisions, SB26-189 section 5 | From 1 January 2027 |
| Attorney General rules take effect (4 CCR 904-6), 6-1-1704(4)(b) and 6-1-1705(3) | From 14 January 2027 |
| Explanation after an adverse outcome, 6-1-1704(3) | Within 30 days after the decision |
| Compliance records kept, 6-1-1702(4) and 6-1-1703 | At least 3 years |

## Gate in CI

```sh
opencomplai check --target US_COLORADO_ADMT --gate US_COLORADO_ADMT --gate-fail-on missing --repo-root .
```

The gate exits 1 when a row reads Missing. A repository with no evidence fails the five evidence-backed rows until the
evidence exists; an attestation lifts a row to Partial or Met as described above.

## Attesting

```json
{
  "compliance_targets": ["US_COLORADO_ADMT"],
  "framework_inputs": {
    "US_COLORADO_ADMT": {
      "attested": {
        "US_COLORADO_ADMT:6-1-1701": {
          "statement": "The hiring screen is a covered ADMT used by us as deployer; no exemption is relied on.",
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
