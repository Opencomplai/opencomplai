# EBA guidelines

Upstream status: the European Banking Authority guidelines in this pack are being withdrawn
in favour of DORA, and the status of each is to be confirmed on the authority's website.
Today 7 of 25 requirements checked from evidence (target 3); the other 18 take a provider
attestation. The mapping is not yet reviewed.

## What it is

`EBA` is a native, attestation-led pack. It carries one row per section of three EBA
guidelines: GL/2019/04 section 3.8 (ICT and security risk, as amended by GL/2025/02),
GL/2019/02 (outsourcing) and GL/2020/06 (loan origination). Ids are as published; each row
is a one-line description in this project's own words. The guidance text is not reproduced.

## Does it apply to you

The pack asks four questions: is the organisation a supervised institution, does it supply
one, does it grant or assess credit, and does it provide payment services. A supplier to an
institution gets the pack as `voluntary`. An organisation that is neither is `not_applicable`.
Answers to the credit and payment questions scope individual rows out. Confirm with your adviser.

## How rows are decided

Every row takes a provider attestation. The 18 `organisational` rows read `Unverified` until you
record one. Seven rows are `hybrid`: they also look for a file in the repository (a vendor register, a
contract checklist, an exit plan and similar) or for an evaluator result. Such a row reads
`Missing` with neither, `Partial` with only one of the two, and `Met` only with both. See
[What moves a row to Met](#what-moves-a-row-to-met).

## Requirements

<!-- rows:start -->
| Requirement | Title | Evidence class | Sources | TTL days | Review |
| --- | --- | --- | --- | --- | --- |
| EBA:GL/2019/04 3.8 | Payment service user relationship management | organisational | attestation: EBA:GL/2019/04 3.8 | 365 | mapping not yet reviewed |
| EBA:GL/2019/02 Section 3 | Outsourcing (Title II, assessment of arrangements) | organisational | attestation: EBA:GL/2019/02 Section 3 | 730 | mapping not yet reviewed |
| EBA:GL/2019/02 Section 4 | Critical or important functions | organisational | attestation: EBA:GL/2019/02 Section 4 | 365 | mapping not yet reviewed |
| EBA:GL/2019/02 Section 5 | Sound governance arrangements and third-party risk | organisational | attestation: EBA:GL/2019/02 Section 5 | 365 | mapping not yet reviewed |
| EBA:GL/2019/02 Section 6 | Sound governance arrangements and outsourcing | organisational | attestation: EBA:GL/2019/02 Section 6 | 365 | mapping not yet reviewed |
| EBA:GL/2019/02 Section 7 | Outsourcing policy | organisational | attestation: EBA:GL/2019/02 Section 7 | 365 | mapping not yet reviewed |
| EBA:GL/2019/02 Section 8 | Conflicts of interests | organisational | attestation: EBA:GL/2019/02 Section 8 | 365 | mapping not yet reviewed |
| EBA:GL/2019/02 Section 9 | Business continuity plans | organisational | attestation: EBA:GL/2019/02 Section 9 | 365 | mapping not yet reviewed |
| EBA:GL/2019/02 Section 10 | Internal audit function | organisational | attestation: EBA:GL/2019/02 Section 10 | 365 | mapping not yet reviewed |
| EBA:GL/2019/02 Section 11 | Documentation requirements | hybrid | attestation: EBA:GL/2019/02 Section 11; artifact: vendor_register (corroborating) | 365 | mapping not yet reviewed |
| EBA:GL/2019/02 Section 12.1 | Supervisory conditions for outsourcing | organisational | attestation: EBA:GL/2019/02 Section 12.1 | 365 | mapping not yet reviewed |
| EBA:GL/2019/02 Section 12.2 | Risk assessment of outsourcing arrangements | organisational | attestation: EBA:GL/2019/02 Section 12.2 | 365 | mapping not yet reviewed |
| EBA:GL/2019/02 Section 12.3 | Due diligence | organisational | attestation: EBA:GL/2019/02 Section 12.3 | 365 | mapping not yet reviewed |
| EBA:GL/2019/02 Section 13 | Contractual phase | hybrid | attestation: EBA:GL/2019/02 Section 13; artifact: contract_checklist (corroborating) | 365 | mapping not yet reviewed |
| EBA:GL/2019/02 Section 13.1 | Sub-outsourcing of critical or important functions | organisational | attestation: EBA:GL/2019/02 Section 13.1 | 365 | mapping not yet reviewed |
| EBA:GL/2019/02 Section 13.2 | Security of data and systems | organisational | attestation: EBA:GL/2019/02 Section 13.2 | 365 | mapping not yet reviewed |
| EBA:GL/2019/02 Section 13.3 | Access, information and audit rights | hybrid | attestation: EBA:GL/2019/02 Section 13.3; artifact: contract_checklist (corroborating) | 365 | mapping not yet reviewed |
| EBA:GL/2019/02 Section 13.4 | Termination rights | hybrid | attestation: EBA:GL/2019/02 Section 13.4; artifact: contract_checklist (corroborating) | 365 | mapping not yet reviewed |
| EBA:GL/2019/02 Section 14 | Oversight of outsourced functions | organisational | attestation: EBA:GL/2019/02 Section 14 | 365 | mapping not yet reviewed |
| EBA:GL/2019/02 Section 15 | Exit strategies | hybrid | attestation: EBA:GL/2019/02 Section 15; artifact: exit_plan (corroborating) | 365 | mapping not yet reviewed |
| EBA:GL/2020/06 4.3 | Credit risk policies and procedures | organisational | attestation: EBA:GL/2020/06 4.3 | 365 | mapping not yet reviewed |
| EBA:GL/2020/06 4.3.3 | Technology-enabled innovation for credit granting | organisational | attestation: EBA:GL/2020/06 4.3.3 | 365 | mapping not yet reviewed |
| EBA:GL/2020/06 4.3.4 | Models for creditworthiness assessment and credit decision-making | hybrid | attestation: EBA:GL/2020/06 4.3.4; artifact: model_card (corroborating); evaluator: EVAL_BIAS_FAIRNESS_V1 | 90 | mapping not yet reviewed |
| EBA:GL/2020/06 4.3.7 | Data infrastructure | hybrid | attestation: EBA:GL/2020/06 4.3.7; artifact: data_provenance_sheet (corroborating) | 365 | mapping not yet reviewed |
| EBA:GL/2020/06 5.1 | Information and documentation | organisational | attestation: EBA:GL/2020/06 5.1 | 365 | mapping not yet reviewed |
<!-- rows:end -->

## Scaffolds

`opencomplai scaffold` can create an outsourcing register at `docs/vendor-register.md`, shared
with the third-party pack. Fill it in; the vendor register probe then finds it.

## Timeline

Both entries are `mapping not yet reviewed`, have no application date and are low confidence.

- `eba.gl_2019_04_sections_withdrawn`: EBA/GL/2025/02 deleted sections 3.1 to 3.7 of GL/2019/04. That change has applied since 20 May 2025. Only section 3.8 stays in this pack. Mapping not yet reviewed.
- `eba.gl_2019_02_repeal_pending`: the GL/2019/02 outsourcing guideline still applies (checked on 22 December 2026). New guidelines on third-party risk for non-ICT services were finalised on 18 September 2026 and will repeal it once they apply; no date is set yet. It covers the GL/2019/02 rows in this pack. Mapping not yet reviewed.

## Run it

`EBA` is an `evaluated` pack: its rows are decided from your repository and your manifest. That is not a certification. To see where a system stands, name the pack with `--target` (it replaces the manifest's `compliance_targets` for that run) and read the gap report:

```sh
opencomplai gaps --manifest system-manifest.json --target EBA
```

To assess it on every run, list it in the manifest instead:

```json
{
  "system_id": "loan-decision-model",
  "intended_purpose": "automated credit scoring for retail lending",
  "compliance_targets": ["EU_AI_ACT", "EBA"]
}
```

`gaps` prints one row per requirement with its status, source, evidence and rationale, and exits `0`: it reports and never fails the build. On a repository with no evidence yet, a row that only a person can vouch for reads `Unverified`, and a row that looks for a file reads `Missing`. The rationale of a `Missing` row names the file or construct to add.

## What moves a row to Met

An attestation is your statement that a requirement is met, recorded as you write it under `framework_inputs.EBA.attested`. Nothing checks it. For a row that also looks for a file in the repository (a `hybrid` row), the two together decide:

| You have | The row reads |
|---|---|
| Neither | `Missing` |
| An attestation, no usable file | `Partial` |
| A usable file, no attestation | `Partial` |
| Both | `Met` |

A row that only an attestation can decide (`organisational`) reads `Unverified` until you record one, then `Met`. A file does not count while it still holds `_fill in_` placeholders or lacks the content the check looks for. An attestation can carry `valid_until`; from the next day the row falls back.

Worked example, `EBA:GL/2019/02 Section 11` (Documentation requirements):

1. `opencomplai scaffold EBA outsourcing_register` writes `docs/vendor-register.md`.
2. Replace every `_fill in_` with your providers, the service each provides and its criticality.
3. Record the attestation in the manifest:

    ```json
    {
      "system_id": "loan-decision-model",
      "intended_purpose": "automated credit scoring for retail lending",
      "compliance_targets": ["EU_AI_ACT", "EBA"],
      "framework_inputs": {
        "EBA": {
          "attested": {
            "EBA:GL/2019/02 Section 11": {
              "statement": "Reviewed and approved by the system owner.",
              "attested_by": "Head of Compliance",
              "attested_at": "2026-12-01"
            }
          }
        }
      }
    }
    ```

4. Run `gaps` again. The row reads `Met`, and its rationale ends `Corroborated by docs/vendor-register.md (vendor_register).` With the attestation but no filled file it reads `Partial`, and the rationale says what is missing.

## Gate in CI

```sh
opencomplai check --manifest system-manifest.json --target EBA --gate EBA --gate-fail-on missing --scan --with-gaps --scan-mode ci
```

`--scan` runs the code scan and `--with-gaps` writes the per-row report into `compliance-artifact.json`. `--scan-mode ci` only sets the exit-code policy; it never scans. `check` also applies the EU AI Act gate, so `failed_controls` can list EU AI Act controls (for example `EU_AIA_ART6_HIGH_RISK`, see [Control codes](../concepts/control-codes.md)) next to the `EBA:` ids. Run `opencomplai gaps --target EBA` for the per-row detail and `opencomplai recommend` for next steps.

The gate exits 1 when a requirement it lists is Missing.

## What stays attested and why

18 rows are `organisational`: they describe governance, contracts or decisions that leave no
file in a repository. Only a person can vouch for them, so each row states why it takes an
attestation. The machine share is a low 7 of 25 because the guidelines are mostly outsourcing
governance; this is shown as it is.

## Review status

Every row and both timeline entries carry `mapping not yet reviewed`, at low confidence, and
are flagged for review. No flag is cleared.

## Disclaimer

Not an audit, certification or legal assessment. A result says what evidence was found, not
that an institution meets any guideline.
