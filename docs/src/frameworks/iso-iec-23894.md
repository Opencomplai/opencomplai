# ISO/IEC 23894

Today 15 of 23 requirements checked from evidence (target 12); the other 8 take a provider
attestation. The mapping is not yet reviewed.

## What it is

`ISO_IEC_23894` is a native, attestation-led pack for ISO/IEC 23894:2023, guidance on AI risk
management. It carries one row per clause that asks for something: principles, framework
(leadership, integration, implementation, evaluation, improvement) and the risk process
(scope, context, criteria, identification, analysis, evaluation, treatment, monitoring,
recording). Ids and titles follow the standard; each note is a line in this project's own
words. The standard's text is not reproduced.

## Does it apply to you

The pack asks two questions: does the organisation develop, provide or use AI systems, and does
a contract or internal policy commit it to the framework. A commitment gives `applies`, an
organisation with no AI systems gets `not_applicable`, anything else is `voluntary`. Confirm
with your adviser.

## How rows are decided

Every row takes a provider attestation. The 8 `organisational` rows read `Unverified` until you
record one. Fifteen rows are `hybrid`: they also look for a file or for a section of the risk
management scaffold. Such a row reads `Missing` with neither, `Partial` with only one of the two,
and `Met` only with both. See [What moves a row to Met](#what-moves-a-row-to-met).

## Requirements

<!-- rows:start -->
| Requirement | Title | Evidence class | Sources | TTL days | Review |
| --- | --- | --- | --- | --- | --- |
| ISO_IEC_23894:Clause 4 | Principles of AI risk management | organisational | attestation: ISO_IEC_23894:Clause 4 | 365 | mapping not yet reviewed |
| ISO_IEC_23894:Clause 5.2 | Leadership and commitment | organisational | attestation: ISO_IEC_23894:Clause 5.2 | 365 | mapping not yet reviewed |
| ISO_IEC_23894:Clause 5.3 | Integration | organisational | attestation: ISO_IEC_23894:Clause 5.3 | 365 | mapping not yet reviewed |
| ISO_IEC_23894:Clause 5.4.1 | Understanding the organization and its context | hybrid | attestation: ISO_IEC_23894:Clause 5.4.1; artifact: scope_statement (corroborating) | 730 | mapping not yet reviewed |
| ISO_IEC_23894:Clause 5.4.2 | Articulating risk management commitment | hybrid | attestation: ISO_IEC_23894:Clause 5.4.2; artifact: policy_ai (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_23894:Clause 5.4.3 | Assigning organizational roles, authorities, responsibilities & accountabilities | organisational | attestation: ISO_IEC_23894:Clause 5.4.3 | 365 | mapping not yet reviewed |
| ISO_IEC_23894:Clause 5.4.4 | Allocating resources | organisational | attestation: ISO_IEC_23894:Clause 5.4.4 | 365 | mapping not yet reviewed |
| ISO_IEC_23894:Clause 5.4.5 | Establishing communication and consultation | organisational | attestation: ISO_IEC_23894:Clause 5.4.5 | 365 | mapping not yet reviewed |
| ISO_IEC_23894:Clause 5.5 | Implementation | organisational | attestation: ISO_IEC_23894:Clause 5.5 | 365 | mapping not yet reviewed |
| ISO_IEC_23894:Clause 5.6 | Evaluation | hybrid | attestation: ISO_IEC_23894:Clause 5.6; artifact: management_review_minutes (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_23894:Clause 5.7.1 | Adapting | organisational | attestation: ISO_IEC_23894:Clause 5.7.1 | 365 | mapping not yet reviewed |
| ISO_IEC_23894:Clause 5.7.2 | Continually improving | hybrid | attestation: ISO_IEC_23894:Clause 5.7.2; artifact: corrective_action_log (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_23894:Clause 6.2 | Communication and consultation | hybrid | attestation: ISO_IEC_23894:Clause 6.2; artifact: iso_iec_23894.risk_process#6.2 (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_23894:Clause 6.3.2 | Defining the scope | hybrid | attestation: ISO_IEC_23894:Clause 6.3.2; artifact: iso_iec_23894.risk_process#6.3.2 (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_23894:Clause 6.3.3 | External and internal context | hybrid | attestation: ISO_IEC_23894:Clause 6.3.3; artifact: iso_iec_23894.risk_process#6.3.3 (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_23894:Clause 6.3.4 | Defining risk criteria | hybrid | attestation: ISO_IEC_23894:Clause 6.3.4; artifact: iso_iec_23894.risk_process#6.3.4 (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_23894:Clause 6.4.2 | Risk identification | hybrid | attestation: ISO_IEC_23894:Clause 6.4.2; artifact: iso_iec_23894.risk_process#6.4.2 (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_23894:Clause 6.4.3 | Risk analysis | hybrid | attestation: ISO_IEC_23894:Clause 6.4.3; artifact: iso_iec_23894.risk_process#6.4.3 (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_23894:Clause 6.4.4 | Risk evaluation | hybrid | attestation: ISO_IEC_23894:Clause 6.4.4; artifact: iso_iec_23894.risk_process#6.4.4 (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_23894:Clause 6.5.2 | Selection of risk treatment options | hybrid | attestation: ISO_IEC_23894:Clause 6.5.2; artifact: iso_iec_23894.risk_process#6.5.2 (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_23894:Clause 6.5.3 | Preparing and implementing risk treatment plans | hybrid | attestation: ISO_IEC_23894:Clause 6.5.3; artifact: iso_iec_23894.risk_process#6.5.3 (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_23894:Clause 6.6 | Monitoring and review | hybrid | attestation: ISO_IEC_23894:Clause 6.6; artifact: iso_iec_23894.risk_process#6.6 (corroborating) | 365 | mapping not yet reviewed |
| ISO_IEC_23894:Clause 6.7 | Recording and reporting | hybrid | attestation: ISO_IEC_23894:Clause 6.7; artifact: iso_iec_23894.risk_process#6.7 (corroborating) | 365 | mapping not yet reviewed |
<!-- rows:end -->

## Scaffolds

`opencomplai scaffold` can create `AI_RISK_MANAGEMENT.md`, a risk management procedure and
register with one section per risk process clause. Fill in the `_fill in_` cells; the
`iso_iec_23894.risk_process` probe then finds each section.

## Timeline

None: a standard without legal application dates.

## Run it

`ISO_IEC_23894` is an `evaluated` pack: its rows are decided from your repository and your manifest. That is not a certification. To see where a system stands, name the pack with `--target` (it replaces the manifest's `compliance_targets` for that run) and read the gap report:

```sh
opencomplai gaps --manifest system-manifest.json --target ISO_IEC_23894
```

To assess it on every run, list it in the manifest instead:

```json
{
  "system_id": "loan-decision-model",
  "intended_purpose": "automated credit scoring for retail lending",
  "compliance_targets": ["EU_AI_ACT", "ISO_IEC_23894"]
}
```

`gaps` prints one row per requirement with its status, source, evidence and rationale, and exits `0`: it reports and never fails the build. On a repository with no evidence yet, a row that only a person can vouch for reads `Unverified`, and a row that looks for a file reads `Missing`. The rationale of a `Missing` row names the file or construct to add.

## What moves a row to Met

An attestation is your statement that a requirement is met, recorded as you write it under `framework_inputs.ISO_IEC_23894.attested`. Nothing checks it. For a row that also looks for a file in the repository (a `hybrid` row), the two together decide:

| You have | The row reads |
|---|---|
| Neither | `Missing` |
| An attestation, no usable file | `Partial` |
| A usable file, no attestation | `Partial` |
| Both | `Met` |

A row that only an attestation can decide (`organisational`) reads `Unverified` until you record one, then `Met`. A file does not count while it still holds `_fill in_` placeholders or lacks the content the check looks for. An attestation can carry `valid_until`; from the next day the row falls back.

Worked example, `ISO_IEC_23894:Clause 6.2` (Communication and consultation):

1. `opencomplai scaffold ISO_IEC_23894 ai_risk_management` writes `AI_RISK_MANAGEMENT.md`.
2. Replace the `_fill in_` in section 6.2 with real text. The check reads that section by its `<!-- clause: ... -->` marker (keep it) and looks for communication or consultation and a word such as stakeholders or recorded.
3. Record the attestation in the manifest:

    ```json
    {
      "system_id": "loan-decision-model",
      "intended_purpose": "automated credit scoring for retail lending",
      "compliance_targets": ["EU_AI_ACT", "ISO_IEC_23894"],
      "framework_inputs": {
        "ISO_IEC_23894": {
          "attested": {
            "ISO_IEC_23894:Clause 6.2": {
              "statement": "Reviewed and approved by the system owner.",
              "attested_by": "Head of Compliance",
              "attested_at": "2026-12-01"
            }
          }
        }
      }
    }
    ```

4. Run `gaps` again. The row reads `Met`, and its rationale ends `Corroborated by AI_RISK_MANAGEMENT.md (iso_iec_23894.risk_process#6.2).` With the attestation but no filled file it reads `Partial`, and the rationale says what is missing.

## Gate in CI

```sh
opencomplai check --manifest system-manifest.json --target ISO_IEC_23894 --gate ISO_IEC_23894 --gate-fail-on missing --scan --with-gaps --scan-mode ci
```

`--scan` runs the code scan and `--with-gaps` writes the per-row report into `compliance-artifact.json`. `--scan-mode ci` only sets the exit-code policy; it never scans. `check` also applies the EU AI Act gate, so `failed_controls` can list EU AI Act controls (for example `EU_AIA_ART6_HIGH_RISK`, see [Control codes](../concepts/control-codes.md)) next to the `ISO_IEC_23894:` ids. Run `opencomplai gaps --target ISO_IEC_23894` for the per-row detail and `opencomplai recommend` for next steps.

The gate exits 1 when a requirement it lists is Missing.

## What stays attested and why

8 rows are `organisational`: they describe leadership, roles, resources and decisions that
leave no file in a repository. Only a person can vouch for them, so each row states why it
takes an attestation. The share checked from evidence is 15 of 23, above the target of 12.

## Review status

Every row carries `mapping not yet reviewed`, at low confidence, and is flagged for founder
review. No flag is cleared.

## Disclaimer

Not an audit, certification or legal assessment. A result says what evidence was found, not
that an organisation meets the guidance.
