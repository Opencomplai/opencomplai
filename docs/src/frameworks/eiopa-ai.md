# EIOPA Opinion on AI governance and risk management

This page covers `EIOPA_AI`, a pack of 8 requirements taken from the EIOPA Opinion on artificial intelligence governance and risk management (section 3, paragraphs 3.1 to 3.38, grouped into 8 rows). The Opinion sets supervisory expectations for insurance and reinsurance undertakings and insurance intermediaries, and creates no new legal duty. Nothing here is an audit, a certification or a legal assessment.

## What it is

A native pack. Each row groups a range of paragraphs, with the ids as published, a one-line description in this project's own words, and links to other frameworks that are the project's own judgement. The guidance text is not reproduced. Every row is at low confidence and reads `mapping not yet reviewed`.

## Does it apply to you

The pack asks two questions in the manifest under `framework_inputs.EIOPA_AI`: whether the organisation is an insurance or reinsurance undertaking or an insurance intermediary (or supplies AI to one), and whether the AI system is prohibited or high-risk under the EU AI Act. An answer of no to the first reads not applicable. A prohibited or high-risk system reads not applicable too, because the Opinion leaves it to the EU AI Act. With no answers the pack reads voluntary. Confirm with your adviser.

## How rows are decided

Every row takes a provider attestation. 7 of 8 requirements are checked from evidence as well: files and conventions in the repository corroborate the attestation. 1 of 8 is attestation only. The target is 4 of 8; the pack is above it. A scaffold left unfilled does not count as evidence. A row reads Met, Partial, Missing or Unverified.

| Evidence class | Rows |
|---|---|
| Machine | 1 |
| Hybrid | 6 |
| Organisational | 1 |

## Requirements

<!-- rows:start -->
| Requirement | Title | Evidence class | Sources | TTL days | Review |
| --- | --- | --- | --- | --- | --- |
| EIOPA_AI:3.1-3.6 | Risk-based approach and proportionality | organisational | attestation: EIOPA_AI:3.1-3.6 | 365 | mapping not yet reviewed |
| EIOPA_AI:3.7-3.11 | Risk management system | hybrid | attestation: EIOPA_AI:3.7-3.11; artifact: risk_register (corroborating); artifact: policy_ai (corroborating) | 365 | mapping not yet reviewed |
| EIOPA_AI:3.12-3.16 | Fairness and ethics | machine | attestation: EIOPA_AI:3.12-3.16; evaluator: EVAL_BIAS_FAIRNESS_V1 | 90 | mapping not yet reviewed |
| EIOPA_AI:3.17-3.21 | Data governance | hybrid | attestation: EIOPA_AI:3.17-3.21; artifact: data_provenance_sheet (corroborating); scan: pii_dataflow (corroborating) | 365 | mapping not yet reviewed |
| EIOPA_AI:3.22-3.24 | Documentation and record keeping | hybrid | attestation: EIOPA_AI:3.22-3.24; artifact: event_log_evidence (corroborating); artifact: technical_documentation_dossier (corroborating) | 365 | mapping not yet reviewed |
| EIOPA_AI:3.25-3.28 | Transparency and explainability | hybrid | attestation: EIOPA_AI:3.25-3.28; artifact: model_card (corroborating); artifact: deployer_instructions (corroborating) | 365 | mapping not yet reviewed |
| EIOPA_AI:3.29-3.33 | Human oversight | hybrid | attestation: EIOPA_AI:3.29-3.33; artifact: human_oversight_construct (corroborating) | 365 | mapping not yet reviewed |
| EIOPA_AI:3.34-3.38 | Accuracy, robustness and cybersecurity | hybrid | attestation: EIOPA_AI:3.34-3.38; evaluator: EVAL_ADVERSARIAL_V1; artifact: security_policy_file (corroborating) | 180 | mapping not yet reviewed |
<!-- rows:end -->

## Scaffolds

One starting document is written into the repository on request: an AI policy (`docs/policies/ai-policy.md`). It has `_fill in_` placeholders. A control template helps with the insurer-side AI controls. They are drafts, not legal advice.

From 0.17.0 it also writes a risk register (`docs/risk-register.md`), instructions for use (`docs/instructions-for-use.md`) and a human oversight record (`docs/human_oversight.md`). An unfilled one does not count as evidence.

## Timeline

This pack has no timeline: a supervisory opinion without application dates of its own.

## Run it

`EIOPA_AI` is an `evaluated` pack: its rows are decided from your repository and your manifest. That is not a certification. To see where a system stands, name the pack with `--target` (it replaces the manifest's `compliance_targets` for that run) and read the gap report:

```sh
opencomplai gaps --manifest system-manifest.json --target EIOPA_AI
```

To assess it on every run, list it in the manifest instead:

```json
{
  "system_id": "loan-decision-model",
  "intended_purpose": "automated credit scoring for retail lending",
  "compliance_targets": ["EU_AI_ACT", "EIOPA_AI"]
}
```

`gaps` prints one row per requirement with its status, source, evidence and rationale, and exits `0`: it reports and never fails the build. On a repository with no evidence yet, a row that only a person can vouch for reads `Unverified`, and a row that looks for a file reads `Missing`. The rationale of a `Missing` row names the file or construct to add.

## What moves a row to Met

An attestation is your statement that a requirement is met, recorded as you write it under `framework_inputs.EIOPA_AI.attested`. Nothing checks it. For a row that also looks for a file in the repository (a `hybrid` row), the two together decide:

| You have | The row reads |
|---|---|
| Neither | `Missing` |
| An attestation, no usable file | `Partial` |
| A usable file, no attestation | `Partial` |
| Both | `Met` |

A row that only an attestation can decide (`organisational`) reads `Unverified` until you record one, then `Met`. A file does not count while it still holds `_fill in_` placeholders or lacks the content the check looks for. An attestation can carry `valid_until`; from the next day the row falls back.

Worked example, `EIOPA_AI:3.7-3.11` (Risk management system):

1. `opencomplai scaffold EIOPA_AI risk_register` writes `docs/risk-register.md`.
2. Replace every `_fill in_` with your own risks and mitigations. This row also accepts an AI policy (`policy_ai`); one of the two files is enough.
3. Record the attestation in the manifest:

    ```json
    {
      "system_id": "loan-decision-model",
      "intended_purpose": "automated credit scoring for retail lending",
      "compliance_targets": ["EU_AI_ACT", "EIOPA_AI"],
      "framework_inputs": {
        "EIOPA_AI": {
          "attested": {
            "EIOPA_AI:3.7-3.11": {
              "statement": "Reviewed and approved by the system owner.",
              "attested_by": "Head of Compliance",
              "attested_at": "2026-12-01"
            }
          }
        }
      }
    }
    ```

4. Run `gaps` again. The row reads `Met`, and its rationale ends `Corroborated by docs/risk-register.md (risk_register).` With the attestation but no filled file it reads `Partial`, and the rationale says what is missing.

## Gate in CI

```sh
opencomplai check --manifest system-manifest.json --target EIOPA_AI --gate EIOPA_AI --gate-fail-on missing --scan --with-gaps --scan-mode ci
```

`--scan` runs the code scan and `--with-gaps` writes the per-row report into `compliance-artifact.json`. `--scan-mode ci` only sets the exit-code policy; it never scans. `check` also applies the EU AI Act gate, so `failed_controls` can list EU AI Act controls (for example `EU_AIA_ART6_HIGH_RISK`, see [Control codes](../concepts/control-codes.md)) next to the `EIOPA_AI:` ids. Run `opencomplai gaps --target EIOPA_AI` for the per-row detail and `opencomplai recommend` for next steps.

The command exits 1 and lists the requirement ids when a row at the chosen level is found.

## What stays attested and why

One row has no evidence a tool can read, and only a person can vouch for it:

- EIOPA_AI:3.1-3.6, risk-based approach and proportionality: that the measures fit the risk of each AI use and the size of the undertaking.

## Review status

Every row is flagged `mapping not yet reviewed`. No flag has been cleared.

## Disclaimer

Evidence found gives Met, Partial or Missing, not a legal conclusion. This pack is not an audit, a certification or legal advice; ask a qualified lawyer about your own duties.
