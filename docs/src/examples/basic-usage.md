# Basic Usage Examples

Common patterns for using Opencomplai in the CLI, Python SDK, and CI. The outputs
below were produced by release 0.17.0.

## CLI: check a minimal-risk system

=== "macOS / Linux"
    ```bash
    # 1. Install
    pip install opencomplai

    # 2. Create manifest
    opencomplai init \
      --system-id "support-bot-v1" \
      --intended-purpose "customer support chatbot"

    # 3. Run compliance check
    opencomplai check
    ```

=== "Windows (PowerShell)"
    ```powershell
    # 1. Install
    pip install opencomplai

    # 2. Create manifest
    opencomplai init --system-id "support-bot-v1" --intended-purpose "customer support chatbot"

    # 3. Run compliance check
    opencomplai check
    ```

Expected output:

```text
WARN: No checker session in manifest. Run opencomplai checker or opencomplai init --interactive for EU AI Act applicability guidance.
Evals: no eval sample set supplied (skipped)

Opencomplai Compliance Check
  system_id:    support-bot-v1
  commit_ref:   abc1234
  result:       PASS
  duration_ms:  0
  signed:       no (OSS unsigned)

  Artifact written to compliance-artifact.json
```

Exit code `0`. The `WARN` line goes to stderr and means the manifest has no
applicability checker session yet; see [Quick Start](../getting-started/quick-start.md#say-who-you-are-the-applicability-checker).
`commit_ref` is `unresolved` outside a Git repository.

## CLI: check a high-risk system

=== "macOS / Linux"
    ```bash
    opencomplai init \
      --system-id "loan-decision-v2" \
      --intended-purpose "automated credit scoring for retail lending"

    opencomplai check
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai init --system-id "loan-decision-v2" --intended-purpose "automated credit scoring for retail lending"
    opencomplai check
    ```

The `AnnexIIIClassifierRule` detects "credit scoring" as an Annex III category, and
the profiling rule reads the same words as profiling of people, so two controls fail:

```text
Opencomplai Compliance Check
  system_id:    loan-decision-v2
  commit_ref:   abc1234
  result:       CONTROL_FAIL
  duration_ms:  0
  signed:       no (OSS unsigned)
  failed_controls: EU_AIA_ART6_HIGH_RISK, EU_AIA_ART6_PROFILING

  Artifact written to compliance-artifact.json
```

Exit code: `1` (`CONTROL_FAIL`). To see what to do about it, ask for the gap list and
the fixes:

=== "macOS / Linux"
    ```bash
    opencomplai check --scan --with-gaps
    opencomplai gaps
    opencomplai recommend
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai check --scan --with-gaps
    opencomplai gaps
    opencomplai recommend
    ```

`gaps` prints one row per article (Met, Partial, Missing or Unverified) and
`recommend` writes a fill-in template for each open row into `fixes/`. What each
failed control means is in
[Reading your result](../getting-started/quick-start.md#reading-your-result).

## CLI: JSON output for scripting

=== "macOS / Linux"
    ```bash
    opencomplai check --output json | jq '.result'
    # "control_fail"

    opencomplai check --output json | jq '.failed_controls'
    # ["EU_AIA_ART6_HIGH_RISK", "EU_AIA_ART6_PROFILING"]
    ```

=== "Windows (PowerShell)"
    ```powershell
    # jq must be installed separately on Windows, or use ConvertFrom-Json
    opencomplai check --output json | ConvertFrom-Json | Select-Object -ExpandProperty result
    opencomplai check --output json | ConvertFrom-Json | Select-Object -ExpandProperty failed_controls
    ```

Without `--scan` and `--with-gaps` the JSON carries the verdict and the control ids
only; `gap_report` and `scan_summary` stay `null`. Add the flags to get the
per-article detail in the same document:

=== "macOS / Linux"
    ```bash
    opencomplai check --scan --with-gaps --output json | jq '.gap_report.articles[] | {article, status}'
    ```

=== "Windows (PowerShell)"
    ```powershell
    (opencomplai check --scan --with-gaps --output json | ConvertFrom-Json).gap_report.articles | Select-Object article, status
    ```

## CLI: validate a manifest before check

=== "macOS / Linux"
    ```bash
    opencomplai validate-manifest system-manifest.json
    # Manifest is valid.
    #   system_id:             loan-decision-v2
    #   intended_purpose:      automated credit scoring for retail lending
    #   compliance_target:     EU_AI_ACT
    #   high_risk_presumption: False

    opencomplai validate-manifest system-manifest.json --output json | jq .
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai validate-manifest system-manifest.json
    # Manifest is valid.
    #   system_id:             loan-decision-v2
    #   intended_purpose:      automated credit scoring for retail lending
    #   compliance_target:     EU_AI_ACT
    #   high_risk_presumption: False

    opencomplai validate-manifest system-manifest.json --output json | ConvertFrom-Json | ConvertTo-Json -Depth 10
    ```

## Python SDK: programmatic assessment

```python
from opencomplai import assess, AssessmentInput, ModelMetadata

def check_model(name: str, version: str, use_case: str) -> bool:
    """Return True if model passes all compliance rules."""
    result = assess(AssessmentInput(
        model=ModelMetadata(
            name=name,
            version=version,
            modality="text",
            use_case=use_case,
            deployment_context="production",
        )
    ))

    print(f"Risk level: {result.risk_level}")
    print(f"Rules: {result.rules_passed} passed, {result.rules_failed} failed")

    for rule in result.rule_results:
        status = "PASS" if rule.passed else "FAIL"
        print(f"  {status} {rule.rule_id}: {rule.rationale[:80]}")

    return result.rules_failed == 0


# Check a minimal-risk system
ok = check_model("chatbot-v1", "2.0.0", "customer support chatbot")
print("Compliance:", "PASS" if ok else "FAIL")
```

The SDK runs the rule engine only: it classifies from the use-case text and the
`answers` you pass. It does not read a manifest's checker session, scan code or build
a gap report. Use the CLI for those.

## Python SDK: profiling with `answers`

```python
from opencomplai import assess, AssessmentInput, ModelMetadata

# The use case text has no profiling vocabulary, so the profiling rule passes.
# Declaring profiling in `answers` makes EU_AIA_ART6_PROFILING fail.
result = assess(AssessmentInput(
    model=ModelMetadata(
        name="support-bot",
        version="1.0.0",
        modality="text",
        use_case="customer support chatbot",
        deployment_context="production",
    ),
    answers={
        "profiling_detected": True,  # triggers EU_AIA_ART6_PROFILING
    }
))

for r in result.rule_results:
    if not r.passed:
        print(f"FAIL: {r.rule_id}")
        print(f"      {r.rationale}")
        print(f"      Reference: {r.reference}")
```

## GitHub Actions: compliance gate

Commit `system-manifest.json` to the repository and point the Action at it. Do not
run `init` in CI: it would replace your manifest with a fresh one.

```yaml
name: Compliance check
on: [push, pull_request]

permissions:
  contents: read
  pull-requests: write # sticky comment

jobs:
  compliance:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7

      - uses: Opencomplai/opencomplai-action@v1
        with:
          manifest: system-manifest.json
          strict: "true"
```

`strict: "true"` adds `--with-gaps --scan --fail-on major --require-exemption-record
--sign-if-available` and posts the summary on the pull request. A softer gate is
`with-gaps: "true"` plus `args: --scan`. The job fails when the check exits non-zero. On a
high-risk system this exits `1` until every gap is closed, and `EU_AIA_ART6_PROFILING` never clears
in 0.17.0 and 0.18.0, so while you close gaps you can add `fail-on-error: "false"` to report without failing the job.
See [GitHub Action](../guides/github-action.md) for every input.

To run the CLI yourself in any CI:

```bash
opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci
```

`--scan` runs the code scan, `--with-gaps` adds the per-article gap report, and
`--scan-mode` (`ci`, `local`, `airgap`) only sets the exit-code policy: in `ci`, a
degraded result exits `1`. It never runs the scan.

## Docker Compose: service-backed check

After starting the full stack:

=== "macOS / Linux"
    ```bash
    docker compose -f infra/compose/docker-compose.yml up -d
    ```

=== "Windows (PowerShell)"
    ```powershell
    docker compose -f infra/compose/docker-compose.yml up -d
    ```

Run the CLI in service-backed mode:

=== "macOS / Linux"
    ```bash
    OPENCOMPLAI_API_URL=http://localhost:8080 opencomplai check
    ```

=== "Windows (PowerShell)"
    ```powershell
    $env:OPENCOMPLAI_API_URL = "http://localhost:8080"
    opencomplai check
    ```

The gateway API routes the check through all services and writes an evidence ledger entry.
