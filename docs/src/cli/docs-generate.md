# docs generate

Generate an EU AI Act Annex IV technical documentation dossier (REQ-DOC-001).

## Synopsis

=== "macOS / Linux"
    ```bash
    opencomplai docs generate --system-id <id> [OPTIONS]
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai docs generate --system-id <id> [OPTIONS]
    ```

## Options

| Option | Default | Description |
|---|---|---|
| `--system-id` | *(required)* | System identifier from the manifest. |
| `--commit-ref` | `HEAD` | Git commit reference for this dossier. |
| `--intended-purpose` | `Not specified` | Primary intended purpose (free-text; copies the manifest value). |
| `--provider-name` | `Unknown Provider` | Legal name of the AI system provider for the dossier cover page. |
| `--output-dir` | `.` | Directory where the generated `dossier_<id>.json` file is written (local mode only). |
| `--output` / `-o` | `human` | Output format: `human` or `json`. |
| `--allow-incomplete` | off | Exit `0` even when the generated dossier fails Annex IV schema validation. Off by default — see [Fail-closed dossier gate](#fail-closed-dossier-gate) below. |
| `--render` | *(none)* | Also write the dossier as `md` (Markdown) and/or `pdf`; repeatable. Local mode only. See [Rendered output](#rendered-output). |
| `--manifest` / `-m` | *(none)* | System manifest written by `init`. Its Annex IV fields (Section 2/3 inputs, metrics, limitations, oversight, agent inventory) reach the generator so the dossier reflects the real system. A missing or invalid file exits `2` |
| `--attestations-file` | *(none)* | Local mode only, and only when the manifest's `compliance_targets` include `ISO_IEC_27090`, the framework the dossier evaluates (otherwise ignored, with a warning). Read an attestation bundle from this file and merge it into the manifest's `framework_inputs` for this run. Offline. [`attestations pull`](attestations.md) writes one. Replaces `attestations` in `opencomplai.yaml`. See [Attestation bundles](../frameworks/more-packs.md#attestation-bundles). |
| `--attestations-remote` | off | Same scope as `--attestations-file`. Fetch the attestation bundle from the endpoint configured in `OPENCOMPLAI_DASHBOARD_URL`, with `OPENCOMPLAI_API_KEY`, and merge it the same way. Without this flag, `--attestations-file` or an `attestations` section in `opencomplai.yaml`, no bundle is read and nothing is fetched. If the fetch fails the run goes on with the manifest alone and prints a warning. Passing it with `--attestations-file` exits `2`. |
| `--push` / `--no-push` | `--no-push` | Publish the dossier's envelope after it is written. Needs `OPENCOMPLAI_API_KEY` and `OPENCOMPLAI_DASHBOARD_URL`, as for [push](push.md). Local mode only: with `OPENCOMPLAI_API_URL` set it prints a warning and publishes nothing |

## Modes

**Service-backed mode** (when `OPENCOMPLAI_API_URL` is set): sends `POST /v1/docs/generate` to the `doc-generator` service. The dossier is stored server-side and its metadata is returned.

**Local mode** (when `OPENCOMPLAI_API_URL` is unset): generates the dossier in-process with the Annex IV generator shipped in `opencomplai-core` (installed with `opencomplai-cli`, so this works from a plain `pip install`) and writes `dossier_<id>.json` to `--output-dir`.

## Examples

=== "macOS / Linux"
    ```bash
    # Service-backed (Docker Compose stack running)
    OPENCOMPLAI_API_URL=http://localhost:8080 opencomplai docs generate \
      --system-id "loan-decision-model" \
      --commit-ref "$(git rev-parse HEAD)" \
      --intended-purpose "automated credit scoring for retail lending" \
      --provider-name "ACME Financial AI"

    # Local generation
    opencomplai docs generate \
      --system-id "loan-decision-model" \
      --intended-purpose "automated credit scoring for retail lending" \
      --provider-name "ACME Financial AI" \
      --output-dir ./compliance-docs/
    ```

=== "Windows (PowerShell)"
    ```powershell
    # Service-backed (Docker Compose stack running)
    $env:OPENCOMPLAI_API_URL = "http://localhost:8080"; opencomplai docs generate --system-id "loan-decision-model" --commit-ref (git rev-parse HEAD) --intended-purpose "automated credit scoring for retail lending" --provider-name "ACME Financial AI"

    # Local generation
    opencomplai docs generate --system-id "loan-decision-model" --intended-purpose "automated credit scoring for retail lending" --provider-name "ACME Financial AI" --output-dir ./compliance-docs/
    ```

## Output (human)

Local mode, a dossier that passes validation:

```text
No eval-report.json found — eval-merged metrics stay unpopulated (run 'opencomplai check --sample-set ...' first).

Annex IV Dossier Generated (local)
  dossier_id:      fa54f157-a9bb-42e5-a604-9fd0a4d9e0fc
  bundle_checksum: sha256:e5a0fb86...
  schema:          valid
  output:          dossier_fa54f157-a9bb-42e5-a604-9fd0a4d9e0fc.json
```

The first line appears only when no `eval-report.json` exists. Service-backed mode prints
`duration_ms` instead of `output`.

## Output (JSON)

```json
{
  "dossier_id": "d4f9c2a1-...",
  "bundle_checksum": "sha256:3e2f1a...",
  "schema_valid": true,
  "duration_ms": 142
}
```

## Sidecar reports (D10)

`--scan-report` and `--eval-report` default to `scan-report.json` and
`eval-report.json` in the current directory — the same files `opencomplai
check`/`opencomplai gaps` write automatically when a scan or eval actually
ran. If either file exists, `generate` loads it and populates the
corresponding wired-evidence fields on the dossier (Section 5 scanner
fields, eval-merged metrics). If neither exists, those fields stay exactly
as empty as they are without them — nothing is fabricated to fill the gap.
See the [Annex IV coverage ledger](../concepts/annex-iv-coverage.md) for
which dossier fields are automated, wired evidence, or provider attestation.

## Fail-closed dossier gate

An invalid Annex IV dossier (`schema_valid: false` — see
[`validate_dossier_schema`](../concepts/annex-iv-coverage.md)) is refused by
default: the dossier is still written to `--output-dir` (or persisted
server-side in service-backed mode) so an auditor can see exactly what
failed, but the process exits `2` (`VALIDATION_FAIL`) instead of `0`. This
also applies to the doc-generator service, which returns HTTP `422` instead
of `200` for the same case.

Existing CI pipelines that relied on `docs generate` always exiting `0` must
add `--allow-incomplete` (CLI) or `allow_incomplete: true` (service request
body) to restore the old behaviour — the dossier is generated and written
identically either way; only the exit code / HTTP status changes.

## Why a high-risk dossier exits 2

A dossier is treated as high-risk when the manifest says `high_risk_presumption: true`
(the applicability checker writes it for a `high_risk_ai_system` verdict), or when the risk
rules classify the text you pass with `--intended-purpose` as high-risk. The `intended_purpose`
inside the manifest does not classify here: a manifest from `init` alone, with no checker
session and no `--intended-purpose` option, gets `risk_class: minimal` and `docs generate`
exits `0` with placeholders, even for a credit-scoring purpose. Run the checker first so
the dossier is held to the high-risk standard. For a high-risk system `docs generate` on a
manifest without the provider fields prints this and exits `2`:

```text
Annex IV Dossier Generated (local)
  dossier_id:      119cf423-6e81-4f40-b723-804d775f7853
  bundle_checksum: sha256:b64ba280...
  schema:          invalid
  output:          dossier_119cf423-6e81-4f40-b723-804d775f7853.json
WARN: section2_complete=false — HIGH risk classification requires populated Section 2 (training_data_description, model_architecture) before audit. Re-run with --manifest pointing to a fully populated manifest.
```

Nothing is wrong with the command. The dossier is **still written**, and the
[`gaps`](gaps.md) row for Art. 11 moves to `PARTIAL` as soon as the file exists (it never
reads `MET`: a dossier is not a conformity assessment). The exit code fails closed
because a high-risk dossier is not valid while its provider sections are placeholders.

The manifest fields that make each section real:

| Annex IV section | Manifest fields | What counts |
|---|---|---|
| 2: system description | `training_data_description` and `model_architecture` | Both set and not empty. Missing either gives the `section2_complete=false` warning. |
| 3: monitoring and control | `human_oversight_measures` (or a [`human_oversight`](../reference/manifest-fields.md#human_oversight) block with a role), `monitoring_approach`, `incident_response_procedure` | All three. |
| 4: metrics | `metrics_appropriateness_rationale` (and `performance_metrics`, `known_limitations`) | The rationale, at least 10 characters. |
| 6: lifecycle changes | `change_log_reference`, or a `lifecycle_changes` entry written `YYYY-MM-DD: what changed` | One of the two. |
| 7: standards | `harmonised_standards` (a catalogue id, or `<standard> — <reason>`), or `alternative_solutions` | One of the two, with a real reason (at least 10 characters). |
| 8: declaration of conformity | `eu_declaration_of_conformity_ref` (and `eu_declaration_of_conformity_sha256`) | The reference. |
| 9: post-market monitoring | `post_market_monitoring_plan_ref`, or `post_market_monitoring_summary` written `YYYY-MM-DD: summary` | One of the two. |

Filling Section 2 alone removes the `section2_complete` warning, but the schema stays
`invalid` and the exit stays `2` until Sections 3, 4, 6, 7, 8 and 9 also hold content,
because the dossier carries `annex_iv_complete: false` until then. The tool records
what you write and never opens a file a `_ref` field points to, so write a pointer only to
a document that exists. The full field list is in
[Manifest fields](../reference/manifest-fields.md#annex-iv-technical-documentation-inputs),
and a filled example for a credit-scoring system is in the
[credit scoring walkthrough](../getting-started/credit-scoring-example.md#generate-the-technical-documentation).
For a non-high-risk system the stubs are accepted and the command exits `0`.

## Rendered output

`--render md` writes `dossier_<id>.md` and `--render pdf` writes `dossier_<id>.pdf` next to the JSON
(`--render md --render pdf` writes both). Without `--render` only the JSON is written. The files show
what the dossier contains and nothing more: a provider placeholder, a "not specified" stub or an empty
field is printed as `NOT PROVIDED`, and a dossier that fails validation, has a stub Section 2 or has
`annex_iv_complete` false starts with an `INCOMPLETE` banner listing why. The exit code is unchanged: an
incomplete HIGH-risk dossier still exits `2` (without `--allow-incomplete`) after its renders are written.
Rendering is not signed and `verify` checks the JSON file only. PDF output needs the `reports` extra
(fpdf2); if it is missing the command exits `1` after writing the JSON and Markdown.

## Cybersecurity section

When the manifest's `compliance_targets` include `ISO_IEC_27090`, the dossier gains a `cybersecurity`
part with one entry per ISO/IEC 27090 row, built from the same statuses `check` and `gaps` report; the
`--scan-report` and `--eval-report` files feed the evaluator rows. Without that target the key is absent
and the dossier is unchanged. It needs local mode: with `OPENCOMPLAI_API_URL` set the command warns and
the dossier made by the service has no such part. See
[ISO/IEC 27090](../concepts/iso-27090.md#in-the-technical-documentation).

## Halt / resume

If the system is currently `HALTED_PENDING_REVIEW` (see
[check](check.md#halt-on-trap-unresolved-high-risk-gap)), `generate` refuses
outright and exits `4` — no dossier is written, and there is no `--force`
bypass. Resume with `opencomplai approve` then `opencomplai resume` before
retrying.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Dossier generated successfully (or generated-but-invalid with `--allow-incomplete`). |
| 1 | Dossier generation failed (local mode error). |
| 2 | Validation error (invalid options **or** the generated dossier failed Annex IV schema validation without `--allow-incomplete` — see [Fail-closed dossier gate](#fail-closed-dossier-gate)). |
| 3 | Service unreachable or policy blocked (service-backed mode only), or, in local mode, `--push` failed to publish (checked before the validation gate's exit `2`). |
| 4 | The system is `HALTED_PENDING_REVIEW` — dossier generation refused until resumed. |
