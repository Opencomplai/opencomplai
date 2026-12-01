# Error Handling

## CLI exit codes

`opencomplai check` produces deterministic exit codes. Use them directly in CI scripts:

| Code | `ScanResult` | Meaning | Action |
|---|---|---|---|
| 0 | `pass` | All controls passed | Proceed |
| 1 | `control_fail` | One or more controls failed | Block; run `opencomplai gaps` and `opencomplai recommend` (see below) |
| 2 | `validation_fail` | Manifest or input validation error, or `check --sign` with no signing key | Fix `system-manifest.json` and re-run `opencomplai validate-manifest`; for signing see [Common Issues](../troubleshooting/common-issues.md) |
| 3 | `policy_block` | A prohibited (Article 5) practice in the declared purpose, or, with `OPENCOMPLAI_API_URL` set, the service could not be reached | Review `intended_purpose`; for a service error see [Service connectivity errors](#service-connectivity-errors) |
| 4 | `trap_detected` | Article 25 substantial-modification trap, raised by `--change-context model_retrain`, `purpose_change` or `capability_extension` | See [Handle a modification halt](handle-a-modification-halt.md) |

The `degraded_complete` state exits with code `0` in `--scan-mode local` and `airgap`, and `1` in
`--scan-mode ci`. The full table is in [Exit codes](../cli/exit-codes.md).

## Handling `control_fail` in CI

A failed check only tells you the control IDs unless you ask for more. In CI, run:

```bash
opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci
```

What each part does:

| Flag | What it does |
|---|---|
| `--manifest system-manifest.json` | The system to check. The default is `system-manifest.json` in the current directory. |
| `--scan` | Runs the code scan under `--repo-root` and adds its summary (`scan_summary`) to the artifact. Without it `scan_summary` is `null`. |
| `--with-gaps` | Adds the per-article `gap_report` (Met, Partial, Missing, Unverified) to the artifact. Without it `gap_report` is `null`. |
| `--scan-mode ci` | Only sets the exit-code policy: a degraded result exits `1`. It does not scan and does not add gaps. |

With the [GitHub Action](github-action.md), `strict: "true"` adds `--with-gaps --scan --fail-on major
--require-exemption-record --sign-if-available` and posts the summary on the pull request.

When the check exits `1`, read the per-article gaps and the next steps:

=== "macOS / Linux"
    ```bash
    opencomplai gaps --sort priority         # per-article Met / Partial / Missing / Unverified
    opencomplai recommend                    # copy-paste templates for each gap, in ./fixes
    python3 -c "import json; a=json.load(open('compliance-artifact.json')); print(a['failed_controls'])"
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai gaps --sort priority         # per-article Met / Partial / Missing / Unverified
    opencomplai recommend                    # copy-paste templates for each gap, in .\fixes
    python -c "import json; a=json.load(open('compliance-artifact.json')); print(a['failed_controls'])"
    ```

`gaps` and `recommend` never change an exit code. [Fix a failed check](fix-a-failed-check.md) walks
through the whole loop. If `gap_report` is `null` in your artifact, see [My check failed but shows no
details](../troubleshooting/common-issues.md#my-check-failed-but-shows-no-details-gap_report-is-null).

### What the common failed controls mean

| Control | Meaning |
|---|---|
| `EU_AIA_ART6_HIGH_RISK` | The manifest describes an Annex III high-risk system, so the high-risk obligations apply. |
| `EU_AIA_ART6_PROFILING` | The purpose describes profiling of people, so the Art. 6(3) derogation cannot apply. |
| `EU_AIA_ART5_UNACCEPTABLE` | The purpose matches a prohibited practice (exit `3`). |
| `EU_AIA_ART25_MODIFICATION_TRAP` | A declared substantial modification (exit `4`). |

Every code is explained in [Control codes](../concepts/control-codes.md). To read the reason a rule
failed, run `opencomplai risk classify --system-id <id> --intended-purpose "<purpose>" -o json` and
read `rationale` in each `rule_results` entry; the `rationale` column of `opencomplai gaps` gives the
reason for each article. You do not need the source tree.
## Gateway API error envelope

All gateway API errors return the standard envelope:

```json
{
  "error_code": "VALIDATION_ERROR",
  "message": "system_id is required",
  "category": "client",
  "retryable": false,
  "correlation_id": "req-abc123"
}
```

`category: "client"` means fix the request. `category: "server"` means retry may help.

## Common error codes

| `error_code` | HTTP | When |
|---|---|---|
| `VALIDATION_ERROR` | 422 | Request body failed schema validation |
| `NOT_FOUND` | 404 | Resource does not exist |
| `SERVICE_UNAVAILABLE` | 503 | A downstream service (risk-engine, evidence-vault, etc.) is unreachable |
| `POLICY_BLOCK` | 403 | Egress proxy blocked the outbound call |

## Service connectivity errors

If `OPENCOMPLAI_API_URL` is set but the service is unreachable, the CLI prints:

```text
Service error: Service call failed: <error>
```

and exits with code 3. Check:

1. `docker compose -f infra/compose/docker-compose.yml ps` — all services should be `running`.
2. `OPENCOMPLAI_API_URL` matches the actual gateway port (default `http://localhost:8080`).
3. Firewall / network rules are not blocking the port.

See [Common Issues](../troubleshooting/common-issues.md) for remediation steps.

## A push rejected for its artifact schema

When `opencomplai push`, `docs generate --push` or a CI connector gets HTTP 422 with
`error_code` `SCHEMA_VIOLATION`, the CLI prints the response and a line starting
`hint:`. The receiving service validates against a closed schema, so a service older
than the CLI can reject a newer artifact. Fix it by upgrading the receiving service first,
then the CLIs that push to it, or by using the CLI version the service was released with.
Exit codes are unchanged.

