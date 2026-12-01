# Debugging

## CLI debugging techniques

### Verbose service calls

The CLI does not expose a `--verbose` flag, but you can inspect the gateway API directly with `curl`:

=== "macOS / Linux"
    ```bash
    # Check gateway health
    curl http://localhost:8080/health

    # Manually call risk classify
    curl -s -X POST http://localhost:8080/v1/risk/classify \
      -H "Content-Type: application/json" \
      -d '{"system_id": "my-model", "intended_purpose": "customer support chatbot"}' \
      | jq .
    ```

=== "Windows (PowerShell)"
    ```powershell
    # Check gateway health
    Invoke-WebRequest -Uri "http://localhost:8080/health"

    # Manually call risk classify (jq must be installed separately, or use ConvertFrom-Json)
    curl.exe -s -X POST http://localhost:8080/v1/risk/classify `
      -H "Content-Type: application/json" `
      -d '{\"system_id\": \"my-model\", \"intended_purpose\": \"customer support chatbot\"}' | ConvertFrom-Json | ConvertTo-Json -Depth 10
    ```

### Inspect the compliance artifact

After every `check` run, `compliance-artifact.json` is written to the current directory. Read it to understand what the CLI produced:

=== "macOS / Linux"
    ```bash
    cat compliance-artifact.json | jq .
    ```

=== "Windows (PowerShell)"
    ```powershell
    Get-Content compliance-artifact.json | ConvertFrom-Json | ConvertTo-Json -Depth 10
    ```

Key fields to inspect:

| Field | What to look for |
|---|---|
| `result` | The terminal state (`pass`, `control_fail`, etc.) |
| `failed_controls` | IDs of failing controls. Look them up in [Control codes](../concepts/control-codes.md) |
| `gap_report` | Per-article Met / Partial / Missing / Unverified rows. `null` unless the run used `--with-gaps`; see [My check failed but shows no details](common-issues.md#my-check-failed-but-shows-no-details-gap_report-is-null) |
| `scan_summary` | The code scan summary. `null` unless the run used `--scan` |
| `evidence_hashes` | Local mode: `sha256:` digests (LF-normalised) of the manifest and, with `--scan` or `--sample-set`, of `scan-report.json` / `eval-report.json`, plus the scan `report_hash`; hashes only, no content. Service-backed mode: ledger event ids |
| `pending_verifications_count` | > 0 means the service stack has pending ground-truth tasks |
| `signature` | `null` when unsigned, including `--sign-if-available` without a key (a warning is printed); base64 string when signed |

### Run the rule engine directly (SDK)

```python
from opencomplai import assess, AssessmentInput, ModelMetadata

result = assess(AssessmentInput(
    model=ModelMetadata(
        name="my-model",
        version="1.0",
        modality="text",
        use_case="customer support chatbot",
        deployment_context="production",
    ),
    answers={"chatbot_disclosure": True},
))

for rule in result.rule_results:
    status = "PASS" if rule.passed else "FAIL"
    print(f"{status} [{rule.rule_id}] {rule.rationale}")
```

For this input it prints `PASS` for all four rules, each with its reason, for example
`PASS [EU_AIA_ART6_HIGH_RISK] Use case 'customer support chatbot' does not match any Annex III high-risk categories.`
This runs entirely in-process without any network calls or Docker stack. To see what a rule looked
for, read its `rationale`; to see what changed between releases, run `opencomplai rules changelog`.

---

## Docker Compose debugging

### Check service status

=== "macOS / Linux"
    ```bash
    docker compose -f infra/compose/docker-compose.yml ps
    ```

=== "Windows (PowerShell)"
    ```powershell
    docker compose -f infra/compose/docker-compose.yml ps
    ```

All services should be `running`. If any show `exited`, check their logs.

### Tail logs for a specific service

=== "macOS / Linux"
    ```bash
    # Gateway API
    docker compose -f infra/compose/docker-compose.yml logs -f gateway-api

    # Risk engine
    docker compose -f infra/compose/docker-compose.yml logs -f risk-engine

    # Evidence vault
    docker compose -f infra/compose/docker-compose.yml logs -f evidence-vault
    ```

=== "Windows (PowerShell)"
    ```powershell
    # Gateway API
    docker compose -f infra/compose/docker-compose.yml logs -f gateway-api

    # Risk engine
    docker compose -f infra/compose/docker-compose.yml logs -f risk-engine

    # Evidence vault
    docker compose -f infra/compose/docker-compose.yml logs -f evidence-vault
    ```

### Common log patterns

| Log message | Meaning |
|---|---|
| `database is uninitialized` (postgres) | `POSTGRES_PASSWORD` not set in `.env` |
| `connection refused` (any service) | PostgreSQL not ready yet — wait 5 s and retry, or check postgres logs |
| `EGRESS_BLOCKED` (egress-proxy) | Outbound request was blocked; expected in air-gap mode |
| `SignatureVerificationError` | Artifact signature does not match the registered signing key |

### Signature did not survive push

The artifact must come from a `check` that stamps `timestamp`, `policy_bundle_version` and `commit_ref` before signing. Re-run `opencomplai check --sign` and push that fresh artifact without editing it.

### Verify the evidence ledger

=== "macOS / Linux"
    ```bash
    python3 tools/verify-ledger/verify_ledger.py \
      --gateway-url http://localhost:8080
    ```

=== "Windows (PowerShell)"
    ```powershell
    python tools\verify-ledger\verify_ledger.py --gateway-url http://localhost:8080
    ```

Expected output:

```text
[INFO]  Checking ledger integrity at: http://localhost:8080/v1/evidence/verify-chain
[PASS]  Evidence ledger chain is valid — no tampering detected
```

---

## Python environment debugging

### Verify installed packages

=== "macOS / Linux"
    ```bash
    uv pip list | grep opencomplai
    ```

=== "Windows (PowerShell)"
    ```powershell
    uv pip list | Select-String opencomplai
    ```

Expected output:

```
opencomplai          <version>
opencomplai-cli      <version>
opencomplai-core     <version>
```

Each package prints the version you installed.

### Check the rule registry

```python
from opencomplai_core.rules import RULE_REGISTRY

for rule in RULE_REGISTRY:
    print(f"{rule.rule_id}: {rule.rule_name}")
```

### Reset local state

=== "macOS / Linux"
    ```bash
    # Remove signing keypair and config (forces fresh init)
    rm -rf ~/.opencomplai/

    # Remove local compliance artifacts
    rm -f compliance-artifact.json system-manifest.json
    ```

=== "Windows (PowerShell)"
    ```powershell
    # Remove signing keypair and config (forces fresh init)
    Remove-Item -Recurse -Force "$env:USERPROFILE\.opencomplai" -ErrorAction SilentlyContinue

    # Remove local compliance artifacts
    Remove-Item compliance-artifact.json, system-manifest.json -ErrorAction SilentlyContinue
    ```

---

## CI debugging

### GitHub Actions: see why a check failed

The `check` step writes `compliance-artifact.json` itself, so you do not need to capture stdout.
Ask for the details and keep the file:

```yaml
- name: Compliance check
  run: opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci --output json
```

- `--scan` runs the code scan, `--with-gaps` adds the per-article `gap_report`. `--scan-mode ci` only
  sets the exit-code policy (a degraded result exits `1`); it does not scan.
- A run without `--with-gaps` leaves `gap_report` `null`, which is the usual reason a failed check
  "shows nothing". See [Common Issues](common-issues.md#my-check-failed-but-shows-no-details-gap_report-is-null).
- With `OPENCOMPLAI_API_URL` set the check runs against the service and exits `3` if it cannot be
  reached. Leave it unset for a local run.
- The [GitHub Action](../guides/github-action.md) does the same with `strict: "true"` and posts the summary on the pull request.

Locally, the next steps after a failure are `opencomplai gaps` and `opencomplai recommend`.

### Upload compliance artifact

```yaml
- name: Upload compliance artifact
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: compliance-artifact
    path: compliance-artifact.json
```

### Inspect exit code meaning

=== "macOS / Linux"
    ```bash
    opencomplai check; echo "Exit code: $?"
    # 0 = pass, 1 = control_fail, 2 = validation_fail, 3 = policy_block, 4 = trap_detected
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai check; Write-Host "Exit code: $LASTEXITCODE"
    # 0 = pass, 1 = control_fail, 2 = validation_fail, 3 = policy_block, 4 = trap_detected
    ```

See [Exit codes](../cli/exit-codes.md) for the full table.
