# risk classify

Classify the risk level for an intended purpose without running a full compliance check. It runs the
four risk rules and prints the rationale for each, which makes it the quickest way to see **why** a
control such as `EU_AIA_ART6_HIGH_RISK` or `EU_AIA_ART6_PROFILING` failed in [`check`](check.md).

## Synopsis

=== "macOS / Linux"
    ```bash
    opencomplai risk classify --system-id <id> --intended-purpose <purpose> [OPTIONS]
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai risk classify --system-id <id> --intended-purpose <purpose> [OPTIONS]
    ```

!!! note
    This is a **subcommand** of `risk`, not a top-level command. The full invocation is `opencomplai risk classify`.

## Options

| Option | Default | Description |
|---|---|---|
| `--system-id` | *(required)* | Unique system identifier. |
| `--intended-purpose` | *(required)* | What the system does, in plain words. It is the text the rules read. |
| `--output` / `-o` | `human` | Output format: `human` or `json`. |

The command does not read a manifest. To check what a manifest says, pass its `intended_purpose`.

## Example

=== "macOS / Linux"
    ```bash
    opencomplai risk classify \
      --system-id "my-model" \
      --intended-purpose "customer support chatbot"
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai risk classify --system-id "my-model" --intended-purpose "customer support chatbot"
    ```

Human output:

```text
Risk level: MINIMAL
Risk classification: MINIMAL. 4 rules passed, 0 rules failed.
```

For a purpose that matches Annex III, the first line reads `Risk level: HIGH` and the second
`Risk classification: HIGH. 2 rules passed, 2 rules failed.` The human output names no rule. Use
`--output json` to see which rules failed and why.

## JSON output

=== "macOS / Linux"
    ```bash
    opencomplai risk classify \
      --system-id "hiring-screener" \
      --intended-purpose "Rank and screen job applicants for recruitment decisions" \
      --output json
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai risk classify --system-id "hiring-screener" --intended-purpose "Rank and screen job applicants for recruitment decisions" --output json
    ```

```json
{
  "model_name": "hiring-screener",
  "model_version": "1.0.0",
  "risk_level": "high",
  "rules_evaluated": 4,
  "rules_passed": 2,
  "rules_failed": 2,
  "rule_results": [
    {
      "rule_id": "EU_AIA_ART5_UNACCEPTABLE",
      "passed": true,
      "rationale": "No prohibited practice signals detected in 'Rank and screen job applicants for recruitment decisions'."
    },
    {
      "rule_id": "EU_AIA_ART6_HIGH_RISK",
      "passed": false,
      "rationale": "Use case 'Rank and screen job applicants for recruitment decisions' matches Annex III categories: employment."
    },
    {
      "rule_id": "EU_AIA_ART6_PROFILING",
      "passed": false,
      "rationale": "Profiling signals detected in use case: applicant, recruitment. System is classified as high-risk per Article 6(3)."
    },
    {
      "rule_id": "EU_AIA_ART25_MODIFICATION_TRAP",
      "passed": true,
      "rationale": "No substantial modification declared in assessment answers."
    }
  ],
  "evidence_summary": "Risk classification: HIGH. 2 rules passed, 2 rules failed.",
  "generated_at": "2026-12-01T17:20:57.697269+00:00"
}
```

(Each entry also has `rule_name` and `reference`; they are left out here for length.)

The `rule_id` values are the ids you see in `failed_controls` from `check`. `risk_level` is one of
`minimal`, `limited`, `high` or `unacceptable`. See [Control codes](../concepts/control-codes.md) for what each
id means.

## Service-backed mode

When `OPENCOMPLAI_API_URL` is set and the service answers, the request goes to the risk engine
instead. The human output is then one line, `Risk class: <CLASS>`, and the JSON is the service's
response. If the service cannot be reached the command falls back to the local engine described above.

## Exit codes

| Code | Meaning |
|---|---|
| `0` | The classification was printed. This includes `HIGH` and `UNACCEPTABLE`: `risk classify` reports a class and never gates CI. Use [`check`](check.md) for that. |
| `2` | A required option is missing, or (service-backed mode) the service rejected the input (HTTP 422). |
| `3` | Service-backed mode: the service returned another error. |

## Difference from `check`

`risk classify` returns a `RiskResult`: the output of the assessment engine only. It has no manifest,
scan, gap report, signing or exit-code gate. `check` runs the full compliance workflow and produces a
`ScanStatusArtifact` (which includes `failed_controls`, `evidence_hashes`, signing, and CI-gate semantics).
