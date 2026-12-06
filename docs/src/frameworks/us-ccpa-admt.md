# California ADMT regulations (beta)

!!! warning "Beta, pending review"
    `US_CCPA_ADMT` is a beta pack. Its row titles, notes and links are this project's own drafts and have not been
    reviewed by a lawyer. Nothing here is an audit, a certification or a legal assessment, and a passing result does
    not mean a system meets California law.

## What it is

New in 0.18.0, as a beta pack.

The California Privacy Protection Agency (CPPA) adopted regulations under the California Consumer Privacy Act (CCPA)
on risk assessments, cybersecurity audits and automated decisionmaking technology (ADMT). The California Office of
Administrative Law approved them on 22 September 2025 and they took effect on 1 January 2026. The text sits in Title 11
of the California Code of Regulations: Article 10 (sections 7150 to 7157) on risk assessments and Article 11 (sections
7200 and 7220 to 7222) on ADMT. A business that already uses ADMT for a significant decision must comply with Article 11
by 1 January 2027. The approved text and the Agency's notices are at <https://cppa.ca.gov/regulations/ccpa_updates.html>.

This pack models only the ADMT and risk assessment duties that bear on an AI system making or driving a significant
decision about a consumer: lending or finance, housing, education, employment or contracting, and health care. It has
nine rows with short titles and notes of this project's own, each citing its section. It does not reproduce the
regulations. Read them at the link above.

Not modelled: the cybersecurity audit duties (Article 9), the other risk assessment triggers, and other California AI
laws and rules, such as the Civil Rights Council's employment regulations on automated-decision systems and the
statutes on training data and generative AI disclosure. They were not read from official text for this pack. Check
each before relying on this page.

## Does it apply to you

Only if you are a business covered by the CCPA and use technology that replaces or substantially replaces human
decisionmaking for a significant decision about a California consumer. A human reviewer counts as real involvement only
if they know how to interpret the output, review it with other relevant information and can change the decision. The
pack has no applicability questions, so row 7200 asks you to record that scoping decision.

## How rows are decided

Every row takes an attestation: a statement from a person that the duty is met. Six rows also look for evidence the
engine already gathers, so a statement without evidence reads Partial rather than Met:

- **Pre-use notice** (7220) reads an AI disclosure file.
- **Opt-out or human appeal** (7221(a)-(b)(1)) reads a human oversight document.
- **Works and does not discriminate** (7221(b)(2)-(3)) reads the bias evaluator (`EVAL_BIAS_FAIRNESS_V1`) when you
  supply an eval sample set, and an evaluation report. A failed evaluator lowers an attested row to Partial.
- **Access** (7222) reads a data subject request procedure.
- **Risk assessment** (7150(b)(3)) reads an AI impact assessment and a data protection impact assessment.
- **Logic and limits** (7152(a)(3)(G)) reads a model card.

Only the model card, evaluation report, impact assessment and request procedure probes check what a document says. The
disclosure and oversight probes look for a file only, so those rows stay Partial at most. The three other rows have no
evidence the tool can read and take an attestation only: scoping, review and retention of assessments, and submission
to the Agency. They read Unverified until you attest.

## Requirements

<!-- rows:start -->
| Requirement | Title | Evidence class | Sources | TTL days | Review |
| --- | --- | --- | --- | --- | --- |
| US_CCPA_ADMT:7200 | Significant decision and ADMT scoping | organisational | attestation: US_CCPA_ADMT:7200 | 365 | mapping not yet reviewed |
| US_CCPA_ADMT:7220 | Pre-use notice | hybrid | attestation: US_CCPA_ADMT:7220; artifact: transparency_notice_evidence (corroborating) | 180 | mapping not yet reviewed |
| US_CCPA_ADMT:7221(a)-(b)(1) | Opt-out or human appeal route | hybrid | attestation: US_CCPA_ADMT:7221(a)-(b)(1); artifact: human_oversight_construct (corroborating) | 180 | mapping not yet reviewed |
| US_CCPA_ADMT:7221(b)(2)-(3) | Evidence the tool works and does not discriminate | hybrid | attestation: US_CCPA_ADMT:7221(b)(2)-(3); evaluator: EVAL_BIAS_FAIRNESS_V1 (corroborating); artifact: evaluation_evidence (corroborating) | 180 | mapping not yet reviewed |
| US_CCPA_ADMT:7222 | Access to ADMT information | hybrid | attestation: US_CCPA_ADMT:7222; artifact: data_subject_request_procedure (corroborating) | 180 | mapping not yet reviewed |
| US_CCPA_ADMT:7150(b)(3) | Risk assessment before ADMT use | hybrid | attestation: US_CCPA_ADMT:7150(b)(3); artifact: ai_impact_assessment (corroborating); artifact: dpia_document (corroborating) | 365 | mapping not yet reviewed |
| US_CCPA_ADMT:7152(a)(3)(G) | ADMT logic, output and limits recorded | hybrid | attestation: US_CCPA_ADMT:7152(a)(3)(G); artifact: model_card (corroborating) | 365 | mapping not yet reviewed |
| US_CCPA_ADMT:7155 | Risk assessment review, update and retention | organisational | attestation: US_CCPA_ADMT:7155 | 365 | mapping not yet reviewed |
| US_CCPA_ADMT:7157 | Risk assessment submission to the Agency | organisational | attestation: US_CCPA_ADMT:7157 | 365 | mapping not yet reviewed |
<!-- rows:end -->

## Timeline

Dates and periods come from the approved regulation text; each entry is marked `mapping not yet reviewed`.

| Entry | Period |
|---|---|
| The regulations take effect | From 1 January 2026 |
| ADMT duties apply, 7200(b) | From 1 January 2027 |
| Risk assessments due for processing already under way, 7155(b) | From 31 December 2027 |
| First submission of risk assessment information, 7157(a) | From 1 April 2028 |
| Risk assessment review and update, 7155(a) | At least every 3 years; updates within 45 days of a material change |

## Gate in CI

```sh
opencomplai check --target US_CCPA_ADMT --gate US_CCPA_ADMT --gate-fail-on missing --repo-root .
```

The gate exits 1 when a row reads Missing. A repository with no evidence fails the six evidence-backed rows until the
evidence exists; an attestation lifts a row to Partial or Met as described above.

## Attesting

```json
{
  "compliance_targets": ["US_CCPA_ADMT"],
  "framework_inputs": {
    "US_CCPA_ADMT": {
      "attested": {
        "US_CCPA_ADMT:7200": {
          "statement": "The loan pre-screen is ADMT used for a significant decision; no human reviews its output.",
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
