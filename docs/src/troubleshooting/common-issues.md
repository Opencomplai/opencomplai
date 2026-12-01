# Common Issues

Real issues encountered during setup and CI integration, with exact remediation steps.

---

## `POSTGRES_PASSWORD` not set — stack refuses to start

**Symptom:**

```text
Error response from daemon: No configuration found for service "postgres"
```

or the PostgreSQL container exits immediately with:

```text
error: database is uninitialized and superuser password is not specified
```

**Cause:** `POSTGRES_PASSWORD` has no default and Docker Compose will not start the PostgreSQL container without it.

**Fix:**

=== "macOS / Linux"
    ```bash
    cd infra/compose
    cp .env.example .env
    # Edit .env and set a real password:
    # POSTGRES_PASSWORD=use_a_strong_random_password_here
    ```

=== "Windows (PowerShell)"
    ```powershell
    cd infra/compose
    Copy-Item .env.example .env
    # Edit .env and set a real password:
    # POSTGRES_PASSWORD=use_a_strong_random_password_here
    ```

---

## Port 8080 is already in use

**Symptom:**

```text
Error starting userland proxy: listen tcp4 0.0.0.0:8080: bind: address already in use
```

**Fix:** Change `GATEWAY_PORT` in `infra/compose/.env`:

```bash
GATEWAY_PORT=8081
```

Then restart the stack and update `OPENCOMPLAI_API_URL` accordingly:

=== "macOS / Linux"
    ```bash
    export OPENCOMPLAI_API_URL=http://localhost:8081
    ```

=== "Windows (PowerShell)"
    ```powershell
    $env:OPENCOMPLAI_API_URL = "http://localhost:8081"
    ```

---

## `OPENCOMPLAI_API_URL` not set — running in local mode unexpectedly

**Symptom:** `opencomplai check` passes even though you expect it to route through the Docker Compose services.

**Cause:** When `OPENCOMPLAI_API_URL` is unset, the CLI silently falls back to local engine mode (no services required). This is correct behaviour for quickstart use, but not for service-backed CI.

**Fix:**

=== "macOS / Linux"
    ```bash
    export OPENCOMPLAI_API_URL=http://localhost:8080
    opencomplai check
    ```

=== "Windows (PowerShell)"
    ```powershell
    $env:OPENCOMPLAI_API_URL = "http://localhost:8080"
    opencomplai check
    ```

Confirm service-backed mode is active by looking for gateway service calls in the output, or by checking `compliance-artifact.json`: service mode lists ledger event ids in `evidence_hashes`, and local mode lists `sha256:` digests (see [Evidence](../concepts/evidence.md)).

---

## `opencomplai init` — "signing keypair already exists"

**Symptom:**

```text
Signing keypair already exists at /home/user/.opencomplai
```

**Cause:** `opencomplai init` is idempotent — it skips key generation if `~/.opencomplai/signing.key` already exists. This is not an error.

**If you want a fresh keypair** (e.g. rotating keys):

=== "macOS / Linux"
    ```bash
    rm ~/.opencomplai/signing.key ~/.opencomplai/signing.pub ~/.opencomplai/config.yaml
    opencomplai init --system-id <id> --intended-purpose <purpose>
    ```

=== "Windows (PowerShell)"
    ```powershell
    Remove-Item "$env:USERPROFILE\.opencomplai\signing.key", "$env:USERPROFILE\.opencomplai\signing.pub", "$env:USERPROFILE\.opencomplai\config.yaml" -ErrorAction SilentlyContinue
    opencomplai init --system-id <id> --intended-purpose <purpose>
    ```

---

## Manifest validation error (exit code 2)

**Symptom:**

```text
Manifest validation error: 1 validation error for SystemManifest
intended_purpose
  Field required
```

or, when the file path is wrong, `Error: manifest file not found: <path>` followed by `Run opencomplai init first.`

**Cause:** The `system-manifest.json` is missing a required field (`system_id`, `intended_purpose`, etc.), the JSON is malformed, or `--manifest` points at a file that does not exist.

**Fix:**

=== "macOS / Linux"
    ```bash
    # Validate and see the field that is wrong
    opencomplai validate-manifest system-manifest.json

    # Or write a fresh manifest (this overwrites the file, so keep a copy of an edited one)
    opencomplai init \
      --system-id "my-system" \
      --intended-purpose "automated credit scoring"
    ```

=== "Windows (PowerShell)"
    ```powershell
    # Validate and see the field that is wrong
    opencomplai validate-manifest system-manifest.json

    # Or write a fresh manifest (this overwrites the file, so keep a copy of an edited one)
    opencomplai init --system-id "my-system" --intended-purpose "automated credit scoring"
    ```

---

## My check failed but shows no details (`gap_report` is null)

**Symptom:** `opencomplai check` exits `1` with `result: control_fail`, a couple of control IDs in
`failed_controls` (for example `EU_AIA_ART6_HIGH_RISK` and `EU_AIA_ART6_PROFILING`), and in
`compliance-artifact.json` the fields `gap_report` and `scan_summary` are `null`.

**Cause:** Nothing is broken. A bare `check`, including one with `--scan-mode ci`, reports the verdict
and the IDs only. `--scan-mode` (`ci`, `local`, `airgap`) just sets the exit-code policy; it never
runs the code scan. The per-article detail is added by `--with-gaps`, and the code scan by `--scan`.

**Fix:** add both flags, then read the gaps:

=== "macOS / Linux"
    ```bash
    opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci
    opencomplai gaps --sort priority
    opencomplai recommend
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci
    opencomplai gaps --sort priority
    opencomplai recommend
    ```

- `gap_report` in the artifact is now filled, with one row per article (Met, Partial, Missing, Unverified).
- `opencomplai gaps` prints those rows as a table. The human output of `check --with-gaps` does not.
- `opencomplai recommend` writes a template per Missing or Partial row into `./fixes`.

In CI, the same fix is `strict: "true"` on the GitHub Action, or the same flags on the CLI, or
`OPENCOMPLAI_CHECK_ARGS="--scan --with-gaps"` for `opencomplai-gha-connector` and
`opencomplai-gitlab-connector`. See [CI integration](../guides/ci-integration.md) and
[Fix a failed check](../guides/fix-a-failed-check.md).

---

## "Unexpected UTF-8 BOM" when reading the manifest (exit code 2)

**Symptom:**

```text
Manifest validation error: Unexpected UTF-8 BOM (decode using utf-8-sig): line 1 column 1 (char 0)
```

`opencomplai check` and `opencomplai validate-manifest` both exit `2`.

**Cause:** the manifest file starts with a byte-order mark. Windows PowerShell 5 adds one when `Set-Content`
or `Out-File` writes with `-Encoding UTF8`. The CLI reads the
manifest as plain UTF-8 JSON and rejects the BOM. `opencomplai init` itself writes a correct file.

**Fix:** write the file without a BOM, or rewrite the one you have:

=== "Windows (PowerShell)"
    ```powershell
    # Rewrite an existing manifest without the BOM
    $t = [IO.File]::ReadAllText("system-manifest.json")
    [IO.File]::WriteAllText("system-manifest.json", $t, (New-Object Text.UTF8Encoding $false))

    # PowerShell 7 only: write new content without a BOM
    $json | Set-Content -Encoding utf8NoBOM system-manifest.json
    ```

=== "macOS / Linux"
    ```bash
    # GNU sed; on macOS use: sed -i '' $'1s/^\xEF\xBB\xBF//' system-manifest.json
    sed -i '1s/^\xEF\xBB\xBF//' system-manifest.json
    ```

Then run `opencomplai validate-manifest system-manifest.json` again. Prefer editing the manifest in an editor
that saves UTF-8 without BOM, or let `opencomplai init` write it.

---

## Exit code 1 stays after `accept` for recruitment, credit and other profiling systems

**Symptom:** you ran `opencomplai accept`, committed the record, and `check` still exits `1`. `failed_controls`
no longer lists `EU_AIA_ART6_HIGH_RISK` but still lists `EU_AIA_ART6_PROFILING` (and any Missing articles).

**Cause:** an acceptance clears only `EU_AIA_ART6_HIGH_RISK`. `EU_AIA_ART6_PROFILING` reports that the
declared purpose is about profiling people (for example recruitment, candidate screening or credit scoring of
individuals). Under Art. 6(3) such a system is always high-risk, so the control keeps failing by design; no flag or
record switches it off. A system in these areas therefore exits `1` on every run.

**What to do:**

1. Check the declared `intended_purpose` is accurate (`opencomplai risk classify ... -o json` shows the words that
   matched). If it overstates what the system does, correct it. Do not reword it only to avoid the signal.
2. If it is accurate, treat exit `1` as the expected baseline and gate on change, not on the absolute exit code:
    - Run `opencomplai check --scan --with-gaps` and keep the artifact. Fail the build on new regressions with
      `opencomplai diff previous/compliance-artifact.json compliance-artifact.json --fail-on-regression`
      (see [Scheduled re-run](../guides/ci-recipes.md#scheduled-re-run)).
    - With the GitHub Action, set `fail-on-error: "false"` and gate on `diff` or on `gap_report` rows in a later step,
      reading the `exit-code` output. Exit codes `2`, `3` and `4` should still fail the job.
    - Close the Missing articles; they are what an acceptance leaves for the check to decide.
3. Record the policy where reviewers can see it, for example in the acceptance statement.

See [Fix a failed check](../guides/fix-a-failed-check.md#step-6-record-the-classification-if-it-is-correct) and
[Exit codes](../cli/exit-codes.md#high-risk-acceptance).

---

## `opencomplai check` exits with code 1 (CONTROL_FAIL)

**Cause:** One or more compliance controls failed. This is the expected blocking behaviour in CI: the pipeline should fail when controls fail. A failed control is often a finding about what the system is. For example `EU_AIA_ART6_HIGH_RISK` means the manifest describes an Annex III high-risk system, so the high-risk obligations apply.

**Fix:**

1. Re-run with `--scan --with-gaps`, then `opencomplai gaps` and `opencomplai recommend` (see the entry above).
2. Look up each ID in `failed_controls` in [Control codes](../concepts/control-codes.md).
3. Close the Missing rows, or, if the classification is accurate, [record an acceptance](../guides/fix-a-failed-check.md#step-6-record-the-classification-if-it-is-correct). If the declared `intended_purpose` is wrong, correct it in `system-manifest.json`.

---

## `opencomplai check` exits with code 4 (TRAP_DETECTED)

**Cause:** `--change-context` was given a value that declares a substantial modification (`model_retrain`, `purpose_change` or `capability_extension`). That trips the Article 25 rule `EU_AIA_ART25_MODIFICATION_TRAP`, and the system is halted for review.

**Fix:** drop the flag if the run was not for such a change. If it was, follow [Handle a modification halt](../guides/handle-a-modification-halt.md): complete the provider obligations, then `opencomplai approve` and `opencomplai resume`.

---

## `opencomplai check` exits with code 3 (POLICY_BLOCK)

**Cause:** A prohibited practice (EU AI Act Art. 5) was found in the declared purpose, or the manifest's checker verdict is `prohibited_practice`. It applies regardless of other controls. With `OPENCOMPLAI_API_URL` set, exit `3` also means the service could not be reached; the message begins `Service error:`.

**Fix:** Review your `intended_purpose`. If it describes a prohibited practice (social scoring, real-time biometric identification in public spaces, etc.), the block is correct by design. If the wording is inaccurate, correct it to say what the system does. For a service error, see [Service connectivity errors](../guides/error-handling.md#service-connectivity-errors).

---

## Signing fails — `cryptography` not installed

**Symptom:**

```text
cryptography not installed — signing disabled. Run: pip install cryptography
```

**Fix:**

=== "macOS / Linux"
    ```bash
    pip install cryptography
    # or, in the editable install:
    uv pip install cryptography
    ```

=== "Windows (PowerShell)"
    ```powershell
    pip install cryptography
    # or, in the editable install:
    uv pip install cryptography
    ```

---

## `opencomplai check --sign` exits 2 - no signing key

**Symptom:**

```text
Error: --sign needs a signing key. Run opencomplai init or set SIGNING_KEY_PRIVATE (base64 PEM). Use --sign-if-available to write an unsigned artifact instead.
```

**Cause:** there is no `~/.opencomplai/signing.key` and `SIGNING_KEY_PRIVATE` is not set (typical in CI). Nothing is written.

**Fix:** run `opencomplai init`, or set `SIGNING_KEY_PRIVATE` to the base64-encoded PEM, or use `--sign-if-available`, which prints a warning (`no signing key ... the artifact will be unsigned`) and writes an unsigned artifact.

---

## Exit code reference

| Code | `ScanResult` | Meaning |
|---|---|---|
| 0 | `pass` | All controls passed. |
| 1 | `control_fail` | One or more controls failed. |
| 2 | `validation_fail` | Manifest or input validation error, or `check --sign` with no signing key. |
| 3 | `policy_block` | A prohibited (Art. 5) practice was found, or the service could not be reached in service-backed mode. |
| 4 | `trap_detected` | Art. 25 substantial-modification trap, from `--change-context`. |

See [Exit codes](../cli/exit-codes.md) for the full table.
