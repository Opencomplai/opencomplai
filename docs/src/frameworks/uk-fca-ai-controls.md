# UK FCA AI control library (beta)

!!! warning "Beta, pending review"
    `UK_FCA_AI_CONTROLS` is a beta pack. Its control titles, notes and Handbook references are this project's own
    drafts and have not been reviewed by a lawyer. Nothing here is an audit, a certification or a legal assessment, and
    a passing result does not mean a firm meets the FCA's rules or expectations.

## What it is

New in 0.18.0, as a beta pack of 20 controls.

A library of 20 controls in twelve domains, written for a UK firm that uses an AI system in a regulated business. Each
control has a short title and note of this project's own, and names the FCA Handbook rules it relates to. It does not
reproduce the rules; read them at <https://handbook.fca.org.uk/>. The FCA does not publish a rulebook for AI, so the
controls are this project's reading of how existing Handbook rules apply to AI systems. They are not FCA requirements
and the FCA has not endorsed them.

| Domain | Controls | Handbook references |
| --- | --- | --- |
| Disclosure | DIS-01 | PRIN 2A.5.3R, PRIN 2A.2.1R and PRIN 2A.6.2R (where the Consumer Duty applies) |
| Consent | CON-01 | PRIN 2A.5.3R, PRIN 2A.2.1R (where the Consumer Duty applies); Payment Services Regulations 2017 reg. 67 for payment or transfer tools (payment service providers only) |
| Payments | PAY-01 | PRIN 2A.2.8R, PRIN 2A.6.2R (where the Consumer Duty applies), SYSC 4.1.1R; Payment Services Regulations 2017 reg. 67 and reg. 100 for payment or transfer tools (payment service providers only) |
| Promotions | PRM-01, PRM-02 | COBS 4.2.1R (for the communications and financial promotions listed in COBS 4.2.1R(2)), COBS 4.10.1G and COBS 4.10.2R (4.10.2R only when approving a promotion for an unauthorised person); PRIN 2A.5.3R (where the Consumer Duty applies) and COBS 4.2.1R (same COBS 4.2.1R(2) scope) |
| Oversight | OVR-01, OVR-02, OVR-03 | PRIN 2.1.1R (Principle 3), SYSC 4.1.1R and PRIN 2A.2.8R (where the Consumer Duty applies); SYSC 15A.2.9R and SYSC 15A.5.3R (only where SYSC 15A applies and the system supports an important business service), SYSC 4.1.6R (rule for common platform firms; guidance for other firms); PRIN 2A.2.1R and PRIN 2A.6.2R (where the Consumer Duty applies) |
| Change management | CHG-01 | SYSC 4.1.1R, SYSC 7.1 (rule for common platform firms; guidance for other firms) and PRIN 2.1.1R (Principle 3) |
| Incidents | INC-01, INC-02, INC-03 | PRIN 2A.2.5R (where the Consumer Duty applies); SYSC 4.1.6R and SYSC 4.1.1-AR(3) (rules for common platform firms); SYSC 4.1.7R (rule for CRR firms and management companies); SYSC 4.1.6R and 4.1.7R are guidance for other firms; DISP 1.3.1R and DISP 1.3.3R (INC-02, INC-03); PRIN 2A.2.5R and PRIN 2A.10.2R (INC-03, where the Consumer Duty applies) |
| Resilience | RES-01, RES-02 | SYSC 15A.2.9R, SYSC 15A.4.1R and SYSC 15A.5.3R (only where SYSC 15A applies and the system supports an important business service); SYSC 8.1.8R(11) and (12) (rule for common platform firms; guidance for other firms) |
| Third-party | TPR-01 | SYSC 8.1.1R, SYSC 8.1.8R(5) and SYSC 8.1.9R (rules for common platform firms; guidance for other firms) |
| Data | DAT-01 | SYSC 4.1.1R, SYSC 7.1 (rule for common platform firms; guidance for other firms) and PRIN 2.1.1R (Principle 3) |
| Audit evidence | AUD-01, AUD-02 | SYSC 9.1 and SYSC 9.1.2-AR (MiFID business only); SYSC 4.1.1R, PRIN 2A.8 (where the Consumer Duty applies), COCON 2.2 (senior managers only) |
| Governance and accountability | GOV-01, GOV-02 | COCON 2.2, SYSC 25 and SYSC 26 (firms under the Senior Managers and Certification Regime only) and PRIN 2A.8 (where the Consumer Duty applies); PRIN 2A.9.8R to 2A.9.12R, PRIN 2A.8.3R and 2A.8.4R, and PRIN 2A.2.5R (GOV-02, where the Consumer Duty applies) |

The twelfth domain, governance and accountability (GOV-01), is there because the other controls need an accountable senior owner, recorded by role; it covers the same ground as `UK_AGENTIC` UKA-06.

## Consumer Duty agent assurance (beta)

Seven of the controls, in six areas, are this project's checklist for an AI agent that deals with retail customers. It
is a way to read the library, not a separate pack: there is nothing extra to turn on, and every row stays beta and
marked as needing review.

| Area | Control | What the evidence shows |
| --- | --- | --- |
| Disclosure | DIS-01 | Customers are told they are dealing with an AI system |
| Consent | CON-01 | A customer agrees before the AI system acts for them, and can say no |
| Misleading output | PRM-02 | What the AI system says is screened for statements that could mislead |
| Vulnerable customers | OVR-03 | Signs of vulnerability are recognised and the customer is passed to a person |
| Complaints and redress | INC-02, INC-03 | Complaints are traced to the decision, and a customer left worse off is put right |
| Outcome reporting | GOV-02 | Customer outcomes are measured, reported to the accountable owner and acted on |

PRM-02, OVR-03, INC-03 and GOV-02 are attestation rows: whether outputs are screened, a vulnerable customer is handed to
a person, redress is paid or outcomes are reported is a fact of how the firm runs, and no repository file settles it.
The Handbook references of INC-03 and GOV-02 were read on handbook.fca.org.uk on 22 December 2026; whether each
reference fits its control is for a reviewer to confirm. The wording of each title and note is this
project's own. Starter documents to fill in and attach as evidence are in
[Consumer Duty agent assurance templates](uk-fca-consumer-duty-templates.md).

COBS 4.2.1R and COBS 4.10 were read on handbook.fca.org.uk on 3 December 2026 (COBS 4.2.1R at https://handbook.fca.org.uk/handbook/cobs4/cobs4s2?view=chapter; COBS 4.10 at https://handbook.fca.org.uk/handbook/cobs4/cobs4s10). COBS 4.10.1G (guidance on systems and controls) and COBS 4.10.2R (confirm compliance before approving a promotion for an unauthorised person) were read on 22 December 2026. COBS 4.2.1R applies only to the communications and financial promotions listed in COBS 4.2.1R(2). The other references are the ones the [UK agentic](uk-agentic.md) pack cites, checked there on 27 November 2026. Rules differ by firm type and permission: COBS 4 covers financial promotions of designated investment business and similar, and promotion rules for other products, such as consumer credit, are not modelled. Some rules apply only where the Consumer Duty applies, to firms under the Senior Managers and Certification Regime, or to a service that is an important business service, and some SYSC 4, 7 and 8 provisions are rules for common platform firms and guidance for other firms. Check the conditions in the Handbook before relying on a row.

Not modelled: the FCA's own statements and good-practice papers, the PRA's rules, and data protection law, which the
ICO supervises and the [GDPR](gdpr.md) pack covers.

## Relation to UK agentic

The [`UK_AGENTIC`](uk-agentic.md) pack checks the agent inventory a manifest declares: its mandates, limits, stop
mechanisms and decision log. This library is a wider set of firm-level controls. Where the same control is evidenced
in a repository, its row reads the same evidence the engine already reads, not the `UK_AGENTIC` rows, so each pack can
be run alone:

- **Decision log and approvals** (AUD-01, AUD-02) read the activity log probe (`oversight-log.json` or
  `agent-log.jsonl`), the file `UK_AGENTIC` UKA-02 and UKA-08 point at.
- **Stop control and oversight** (OVR-01, OVR-02) read the human oversight probe.
- **AI disclosure** (DIS-01) reads the AI transparency notice probe `UK_AGENTIC` UKA-05 uses.
- **Fallback** (RES-01, RES-02) reads the continuity plan and the exit plan.

These probes look for a file, so a row that reads only one stays Partial at most. What the manifest declares, such as
a tool's approval gate or limit, is still checked only by `UK_AGENTIC`; run both for an agentic system.

## Does it apply to you

Only if you are an FCA-regulated firm, or supply one, and use AI in its business. The pack has six applicability
questions, and a control that does not apply to your system can be taken out of the report instead of attested away:

```sh
opencomplai scope UK_FCA_AI_CONTROLS --answer customer_facing=no --answer moves_money=no
```

| Question | Answer no and these rows go |
| --- | --- |
| `customer_facing` | DIS-01, CON-01, PRM-02, OVR-03, INC-02, INC-03, GOV-02 |
| `moves_money` | PAY-01 |
| `financial_promotions` | PRM-01 |
| `outsourced_ai` | TPR-01 |
| `important_business_service` | RES-01 |
| `outsourced_ai` and `important_business_service` both no | RES-02 |
| `holds_customer_data` | DAT-01 |

The oversight, change management, incident handling, audit evidence and governance controls (OVR-01, OVR-02, CHG-01,
INC-01, AUD-01, AUD-02, GOV-01) always stay in. An unanswered question never takes a row out, and a row you have
attested stays in. The answers are written to `framework_inputs.UK_FCA_AI_CONTROLS.scope` in the manifest and the
report lists the rows taken out with their reasons.

## How rows are decided

Every row takes an attestation: a statement from a person that the control is in place. 11 rows also look for evidence
the engine already gathers, so a statement without evidence reads Partial rather than Met (attested):

- **Disclosure** reads an AI disclosure file.
- **Oversight and stop control** read a human oversight document.
- **Change management** reads a change management policy, the code review rules and a CI test workflow.
- **Incident handling** reads an incident response plan and an incident notification template.
- **Resilience** reads a continuity plan, a restore test report and an exit plan.
- **Third-party** reads a vendor register, a contract checklist and a supplier policy.
- **Data** reads a data provenance sheet and a record of processing.
- **Audit evidence** reads the activity log.

Most of these probes check what a document says. The 9 other rows (CON-01, PAY-01, PRM-01, PRM-02, OVR-03, INC-02,
INC-03, GOV-01 and GOV-02) have no evidence the tool can read and take an attestation only. They read Unverified until you attest, and Met (attested) once you do.

**Met (attested) and `UK_AGENTIC` (pending legal review).** In the beta, `UK_AGENTIC` never shows Met: the best result is PASS (declared, not verified), because a declaration or a file in the repository cannot show that a control works. A `UK_FCA_AI_CONTROLS` row that reaches Met through a person's attestation is shown as Met (attested): that means someone recorded a statement that the control is in place, not that OpenComplAI verified it. The two packs can appear in the same report; a Met (attested) result next to a UK_AGENTIC warning is not a contradiction.

Only the nine attestation-only rows (CON-01, PAY-01, PRM-01, PRM-02, OVR-03, INC-02, INC-03, GOV-01, GOV-02) reach Met (attested) on an attestation alone. Of the eleven evidence-backed rows, six (CHG-01, INC-01, RES-01, RES-02, TPR-01, DAT-01) reach Met (attested) when an attestation is accompanied by corroborating evidence whose content markers hold. The other five (DIS-01, OVR-01, OVR-02, AUD-01, AUD-02) stay Partial on the current probes, even with a matching file, because those probes have no content markers.

Met (attested) is a display label: the `gaps` table and the HTML and PDF report print it, and `--output json` and the
CSV report keep the status `met` with source `attestation`.

## The control-by-control evidence report

Each control is one row, so the existing per-pack outputs are the control-by-control evidence report:

```sh
opencomplai gaps --target UK_FCA_AI_CONTROLS --output json > gaps.json
opencomplai gaps --target UK_FCA_AI_CONTROLS
opencomplai report --gap-report gaps.json --output report.html
```

`gaps` prints a table with a status, the evidence found and a rationale for each control, and `--output json` gives
the same rows. `report` adds a section for the pack with each control's status, evidence class and evidence pointers;
`--output report.csv` writes one line per requirement for a spreadsheet.
## Requirements

How long an attestation stays current (90, 180 or 365 days, by row) is this project's heuristic, not a period set by the FCA Handbook.

<!-- rows:start -->
| Requirement | Title | Evidence class | Sources | TTL days | Review |
| --- | --- | --- | --- | --- | --- |
| UK_FCA_AI_CONTROLS:DIS-01 | Customers told they are dealing with an AI | hybrid | attestation: UK_FCA_AI_CONTROLS:DIS-01; artifact: transparency_notice_evidence (corroborating) | 180 | mapping not yet reviewed |
| UK_FCA_AI_CONTROLS:CON-01 | Customer agreement before an AI-initiated action | organisational | attestation: UK_FCA_AI_CONTROLS:CON-01 | 180 | mapping not yet reviewed |
| UK_FCA_AI_CONTROLS:PAY-01 | Approval gate or limit on payment and credit actions | organisational | attestation: UK_FCA_AI_CONTROLS:PAY-01 | 90 | mapping not yet reviewed |
| UK_FCA_AI_CONTROLS:PRM-01 | Financial promotions made or approved by AI are checked | organisational | attestation: UK_FCA_AI_CONTROLS:PRM-01 | 90 | mapping not yet reviewed |
| UK_FCA_AI_CONTROLS:PRM-02 | Customer-facing AI output is screened for misleading content | organisational | attestation: UK_FCA_AI_CONTROLS:PRM-02 | 90 | mapping not yet reviewed |
| UK_FCA_AI_CONTROLS:OVR-01 | Human oversight and escalation thresholds | hybrid | attestation: UK_FCA_AI_CONTROLS:OVR-01; artifact: human_oversight_construct (corroborating) | 180 | mapping not yet reviewed |
| UK_FCA_AI_CONTROLS:OVR-02 | Stop control that has been tried | hybrid | attestation: UK_FCA_AI_CONTROLS:OVR-02; artifact: human_oversight_construct (corroborating) | 90 | mapping not yet reviewed |
| UK_FCA_AI_CONTROLS:OVR-03 | Vulnerable customers are recognised and passed to a person | organisational | attestation: UK_FCA_AI_CONTROLS:OVR-03 | 90 | mapping not yet reviewed |
| UK_FCA_AI_CONTROLS:CHG-01 | Change management for models, prompts and tools | hybrid | attestation: UK_FCA_AI_CONTROLS:CHG-01; artifact: policy_change_management (corroborating); artifact: code_review_rules (corroborating); artifact: ci_test_workflow (corroborating) | 180 | mapping not yet reviewed |
| UK_FCA_AI_CONTROLS:INC-01 | Incident handling for AI failures | hybrid | attestation: UK_FCA_AI_CONTROLS:INC-01; artifact: incident_response_plan (corroborating); artifact: incident_notification_template (corroborating) | 180 | mapping not yet reviewed |
| UK_FCA_AI_CONTROLS:INC-02 | Complaints about AI-assisted decisions are traced | organisational | attestation: UK_FCA_AI_CONTROLS:INC-02 | 365 | mapping not yet reviewed |
| UK_FCA_AI_CONTROLS:INC-03 | Customers harmed by an AI output are put right | organisational | attestation: UK_FCA_AI_CONTROLS:INC-03 | 180 | mapping not yet reviewed |
| UK_FCA_AI_CONTROLS:RES-01 | Continuity of an important business service that uses AI | hybrid | attestation: UK_FCA_AI_CONTROLS:RES-01; artifact: continuity_plan (corroborating); artifact: restore_test_report (corroborating) | 180 | mapping not yet reviewed |
| UK_FCA_AI_CONTROLS:RES-02 | Fallback when the AI or its provider is unavailable | hybrid | attestation: UK_FCA_AI_CONTROLS:RES-02; artifact: exit_plan (corroborating); artifact: continuity_plan (corroborating) | 180 | mapping not yet reviewed |
| UK_FCA_AI_CONTROLS:TPR-01 | Oversight of third-party and outsourced AI | hybrid | attestation: UK_FCA_AI_CONTROLS:TPR-01; artifact: vendor_register (corroborating); artifact: contract_checklist (corroborating); artifact: policy_supplier (corroborating) | 365 | mapping not yet reviewed |
| UK_FCA_AI_CONTROLS:DAT-01 | Data used by the AI system is known and controlled | hybrid | attestation: UK_FCA_AI_CONTROLS:DAT-01; artifact: data_provenance_sheet (corroborating); artifact: record_of_processing (corroborating) | 365 | mapping not yet reviewed |
| UK_FCA_AI_CONTROLS:AUD-01 | Decision log that can be relied on | hybrid | attestation: UK_FCA_AI_CONTROLS:AUD-01; artifact: event_log_evidence (corroborating) | 90 | mapping not yet reviewed |
| UK_FCA_AI_CONTROLS:AUD-02 | Record that a human approved the action | hybrid | attestation: UK_FCA_AI_CONTROLS:AUD-02; artifact: event_log_evidence (corroborating) | 90 | mapping not yet reviewed |
| UK_FCA_AI_CONTROLS:GOV-01 | Accountable senior owner for the AI system | organisational | attestation: UK_FCA_AI_CONTROLS:GOV-01 | 180 | mapping not yet reviewed |
| UK_FCA_AI_CONTROLS:GOV-02 | Customer outcomes of the AI system are monitored and reported | organisational | attestation: UK_FCA_AI_CONTROLS:GOV-02 | 90 | mapping not yet reviewed |
<!-- rows:end -->

## Gate in CI

```sh
opencomplai check --target UK_FCA_AI_CONTROLS --gate UK_FCA_AI_CONTROLS --gate-fail-on missing --repo-root .
```

The gate exits 1 when a row reads Missing. A repository with no evidence fails the 11 evidence-backed rows until the
evidence exists; an attestation lifts a row to Partial or Met (attested) as described above. A gate example is in
`examples/framework-gates/UK_FCA_AI_CONTROLS/opencomplai.yaml`.

## Attesting

```json
{
  "compliance_targets": ["UK_FCA_AI_CONTROLS"],
  "framework_inputs": {
    "UK_FCA_AI_CONTROLS": {
      "attested": {
        "UK_FCA_AI_CONTROLS:PRM-01": {
          "statement": "An AI-drafted promotion is reviewed and signed off by the compliance team before it is published.",
          "attested_by": "Head of Compliance",
          "attested_at": "2026-11-30"
        }
      }
    }
  }
}
```

## Review status

Every row is flagged `mapping not yet reviewed`, with low confidence. The EU AI Act article links are this project's
own. A link says two requirements cover related ground; it is not a claim that meeting one meets the other.

## Disclaimer

This page describes what the tool checks. It is not an audit, certification or legal assessment. Counts are draft
estimates.
