# ISO/IEC 42005

## What it is

ISO/IEC 42005:2025 gives guidance on assessing the impact of an AI system on people and
society. Opencomplai carries it as the native target `ISO_IEC_42005`, with 20 requirements.
Each row has a clause id, a title and a note in this project's own words describing the
evidence we look for. The standard's text is not reproduced.

## Does it apply to you

It is voluntary guidance. Nothing in it is a legal duty, and a team that runs an
AI impact assessment can use it as a structure for that work. Two scope answers under
`framework_inputs.ISO_IEC_42005.scope` take clauses out of the report when they do not
fit your system.

## How rows are decided

Each row carries an evidence class:

- **hybrid**: the row looks for a section of the assessment file in the repository and also
  takes an attestation from you. With neither it reads Missing, with only one of the two
  Partial, and with both Met.
- **organisational**: only an attestation decides the row. It reads Unverified until you
  record one.

See [What moves a row to Met](#what-moves-a-row-to-met).

## Requirements

17 of 20 requirements are checked from evidence (target 15). The other 3 take an
attestation only.

<!-- rows:start -->
| Requirement | Title | Evidence class | Sources | TTL days | Review |
| --- | --- | --- | --- | --- | --- |
| ISO_IEC_42005:Clause 5.2 | Documenting the process | hybrid | attestation: ISO_IEC_42005:Clause 5.2; artifact: iso_iec_42005.impact_assessment#5.2 (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42005:Clause 5.3 | Integration with other organizational management processes | organisational | attestation: ISO_IEC_42005:Clause 5.3 | 365 | mapping not yet reviewed |
| ISO_IEC_42005:Clause 5.4 | Timing of AI system impact assessment | hybrid | attestation: ISO_IEC_42005:Clause 5.4; artifact: iso_iec_42005.impact_assessment#5.4 (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42005:Clause 5.5 | Scope of the AI system impact assessment | hybrid | attestation: ISO_IEC_42005:Clause 5.5; artifact: iso_iec_42005.impact_assessment#5.5 (corroborating) | 730 | mapping not yet reviewed |
| ISO_IEC_42005:Clause 5.6 | Allocating responsibilities | hybrid | attestation: ISO_IEC_42005:Clause 5.6; artifact: iso_iec_42005.impact_assessment#5.6 (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42005:Clause 5.7 | Establishing thresholds for sensitive uses, restricted uses and impact scales | hybrid | attestation: ISO_IEC_42005:Clause 5.7; artifact: iso_iec_42005.impact_assessment#5.7 (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42005:Clause 5.8 | Performing the AI system impact assessment | organisational | attestation: ISO_IEC_42005:Clause 5.8 | 365 | mapping not yet reviewed |
| ISO_IEC_42005:Clause 5.9 | Analysing the results of the AI system impact assessment | organisational | attestation: ISO_IEC_42005:Clause 5.9 | 365 | mapping not yet reviewed |
| ISO_IEC_42005:Clause 5.10 | Recording and reporting | hybrid | attestation: ISO_IEC_42005:Clause 5.10; artifact: iso_iec_42005.impact_assessment#5.10 (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42005:Clause 5.11 | Approval process | hybrid | attestation: ISO_IEC_42005:Clause 5.11; artifact: iso_iec_42005.impact_assessment#5.11 (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42005:Clause 5.12 | Monitoring and review | hybrid | attestation: ISO_IEC_42005:Clause 5.12; artifact: iso_iec_42005.impact_assessment#5.12 (corroborating) | 90 | mapping not yet reviewed |
| ISO_IEC_42005:Clause 6.2 | Scope of the AI system impact assessment | hybrid | attestation: ISO_IEC_42005:Clause 6.2; artifact: iso_iec_42005.impact_assessment#6.2 (corroborating) | 730 | mapping not yet reviewed |
| ISO_IEC_42005:Clause 6.3 | AI system information | hybrid | attestation: ISO_IEC_42005:Clause 6.3; artifact: iso_iec_42005.impact_assessment#6.3 (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42005:Clause 6.4 | Data information and quality | hybrid | attestation: ISO_IEC_42005:Clause 6.4; artifact: iso_iec_42005.impact_assessment#6.4 (corroborating) | 180 | mapping not yet reviewed |
| ISO_IEC_42005:Clause 6.5 | Algorithm and model information | hybrid | attestation: ISO_IEC_42005:Clause 6.5; artifact: iso_iec_42005.impact_assessment#6.5 (corroborating) | 180 | mapping not yet reviewed |
| ISO_IEC_42005:Clause 6.6 | Deployment environment | hybrid | attestation: ISO_IEC_42005:Clause 6.6; artifact: iso_iec_42005.impact_assessment#6.6 (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42005:Clause 6.7 | Relevant interested parties | hybrid | attestation: ISO_IEC_42005:Clause 6.7; artifact: iso_iec_42005.impact_assessment#6.7 (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42005:Clause 6.8.2 | Benefits and harms | hybrid | attestation: ISO_IEC_42005:Clause 6.8.2; artifact: iso_iec_42005.impact_assessment#6.8.2 (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42005:Clause 6.8.3 | AI system failures and reasonably foreseeable misuse | hybrid | attestation: ISO_IEC_42005:Clause 6.8.3; artifact: iso_iec_42005.impact_assessment#6.8.3 (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_42005:Clause 6.9 | Measures to address harms and benefits | hybrid | attestation: ISO_IEC_42005:Clause 6.9; artifact: iso_iec_42005.impact_assessment#6.9 (corroborating) | 365 | mapping not yet reviewed |
<!-- rows:end -->

## Scaffolds

`opencomplai scaffold` writes a starting `AI_IMPACT_ASSESSMENT.md` with one marked
section per clause. Each section holds a `_fill in_` marker until you write it.

## Timeline (none)

This pack has no timeline: a standard without legal application dates.

## Run it

`ISO_IEC_42005` is an `evaluated` pack: its rows are decided from your repository and your manifest. That is not a certification. To see where a system stands, name the pack with `--target` (it replaces the manifest's `compliance_targets` for that run) and read the gap report:

```sh
opencomplai gaps --manifest system-manifest.json --target ISO_IEC_42005
```

To assess it on every run, list it in the manifest instead:

```json
{
  "system_id": "loan-decision-model",
  "intended_purpose": "automated credit scoring for retail lending",
  "compliance_targets": ["EU_AI_ACT", "ISO_IEC_42005"]
}
```

`gaps` prints one row per requirement with its status, source, evidence and rationale, and exits `0`: it reports and never fails the build. On a repository with no evidence yet, a row that only a person can vouch for reads `Unverified`, and a row that looks for a file reads `Missing`. The rationale of a `Missing` row names the file or construct to add.

## What moves a row to Met

An attestation is your statement that a requirement is met, recorded as you write it under `framework_inputs.ISO_IEC_42005.attested`. Nothing checks it. For a row that also looks for a file in the repository (a `hybrid` row), the two together decide:

| You have | The row reads |
|---|---|
| Neither | `Missing` |
| An attestation, no usable file | `Partial` |
| A usable file, no attestation | `Partial` |
| Both | `Met` |

A row that only an attestation can decide (`organisational`) reads `Unverified` until you record one, then `Met`. A file does not count while it still holds `_fill in_` placeholders or lacks the content the check looks for. An attestation can carry `valid_until`; from the next day the row falls back.

Worked example, `ISO_IEC_42005:Clause 5.2` (Documenting the process):

1. `opencomplai scaffold ISO_IEC_42005 impact_assessment` writes `AI_IMPACT_ASSESSMENT.md`.
2. Replace the `_fill in_` in section 5.2 with real text. The check reads that section by its `<!-- clause: ... -->` marker (keep it) and looks for the words process or procedure and a word such as documented, written or maintained.
3. Record the attestation in the manifest:

    ```json
    {
      "system_id": "loan-decision-model",
      "intended_purpose": "automated credit scoring for retail lending",
      "compliance_targets": ["EU_AI_ACT", "ISO_IEC_42005"],
      "framework_inputs": {
        "ISO_IEC_42005": {
          "attested": {
            "ISO_IEC_42005:Clause 5.2": {
              "statement": "Reviewed and approved by the system owner.",
              "attested_by": "Head of Compliance",
              "attested_at": "2026-12-01"
            }
          }
        }
      }
    }
    ```

4. Run `gaps` again. The row reads `Met`, and its rationale ends `Corroborated by AI_IMPACT_ASSESSMENT.md (iso_iec_42005.impact_assessment#5.2).` With the attestation but no filled file it reads `Partial`, and the rationale says what is missing.

## Gate in CI

```sh
opencomplai check --manifest system-manifest.json --target ISO_IEC_42005 --gate ISO_IEC_42005 --gate-fail-on missing --scan --with-gaps --scan-mode ci
```

`--scan` runs the code scan and `--with-gaps` writes the per-row report into `compliance-artifact.json`. `--scan-mode ci` only sets the exit-code policy; it never scans. `check` also applies the EU AI Act gate, so `failed_controls` can list EU AI Act controls (for example `EU_AIA_ART6_HIGH_RISK`, see [Control codes](../concepts/control-codes.md)) next to the `ISO_IEC_42005:` ids. Run `opencomplai gaps --target ISO_IEC_42005` for the per-row detail and `opencomplai recommend` for next steps.

The gate exits 1 when a row reads Missing.

## What stays attested and why

Clauses 5.3, 5.8 and 5.9 concern how the organisation runs and governs its assessment
process. No file in a repository shows that, so these rows take an attestation only.

## Review status

The row mappings are this project's own, flagged low confidence: mapping not yet reviewed.

## Disclaimer

This page describes what the tool checks. It is not an audit, certification or legal
assessment. Percentages and counts are draft estimates.
