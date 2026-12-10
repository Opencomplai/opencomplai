# check

Run a full compliance check against EU AI Act rules. Other target frameworks can be
assessed alongside (`--with-gaps`) and, if you opt in, gate the check too (see
[Gating other frameworks](#gating-other-frameworks) and [Frameworks](../frameworks/index.md)).

## Three flags that look alike

`--scan-mode`, `--scan` and `--with-gaps` do three different jobs. Mixing them up is the most
common reason a check "fails with no detail".

| Flag | What it does | Runs the code scan? | Adds the per-article gap list? | Changes the exit code? |
|---|---|:---:|:---:|---|
| **--scan-mode** (`ci`, `local`, `airgap`) | Sets the exit-code policy for one case: a degraded-complete result. That result only exists in service-backed mode (`OPENCOMPLAI_API_URL` set), where `ci` exits `1` and `local` or `airgap` exit `0`. | **No** | **No** | In a normal local run, no. It changes nothing. |
| **--scan** | Runs the code scan under `--repo-root` and adds `scan_summary` to the artifact. Writes `scan-report.json`. | **Yes** | No | Only with `--fail-on` (see below) or when a detector errors. |
| **--with-gaps** | Adds `gap_report`, one Met / Partial / Missing / Unverified row per EU AI Act article, to `compliance-artifact.json`. | No | **Yes** | Never. It is informational. |

!!! warning "A bare `check` gives a verdict and nothing else"
    `opencomplai check --manifest system-manifest.json --scan-mode ci --output json` runs neither
    the code scan nor the gap report. If the system fails, you get `result: control_fail`, the ids
    in `failed_controls`, and `null` in `scan_summary` and `gap_report`. That is expected, not a bug.
    `--scan-mode ci` does not scan. Add `--scan --with-gaps` for the detail, then read
    [Reading a failed result](#reading-a-failed-result).

The human output never prints the gap table, even with `--with-gaps`: the rows go into
`compliance-artifact.json` (and into `--output json`). To read them as a table, run
[`opencomplai gaps`](gaps.md).

## Recommended command for CI

GitHub Action (recommended):

```yaml
- uses: Opencomplai/opencomplai-action@v1
  with:
    manifest: system-manifest.json
    strict: "true"
```

`strict: "true"` adds `--with-gaps --scan --fail-on major --require-exemption-record --sign-if-available`
and posts the summary on the pull request. For a softer gate, use `with-gaps: "true"` and `args: --scan`.
On a high-risk system this exits `1` until every gap is closed, and `EU_AIA_ART6_PROFILING` never clears
in 0.17.0 and 0.18.0, so while you close gaps you can add `fail-on-error: "false"` to report without failing the job.
See [GitHub Action](../guides/github-action.md).

Plain CLI in any CI:

=== "macOS / Linux"
    ```bash
    opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci
    ```

Add `--fail-on major` if scan findings should fail the build. Without `--fail-on`, `--scan` records
findings but does not change the exit code.

## Reading a failed result

A worked example. The manifest says `intended_purpose: "Rank and screen job applicants for
recruitment decisions"`. This is the command from [Recommended command for CI](#recommended-command-for-ci):

=== "macOS / Linux"
    ```bash
    opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci
    echo "exit code: $?"
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci
    "exit code: $LASTEXITCODE"
    ```

Output (trimmed):

```text
Opencomplai Compliance Check
  system_id:    hiring-screener
  commit_ref:   abc1234
  result:       CONTROL_FAIL
  duration_ms:  0
  signed:       no (OSS unsigned)
  failed_controls: EU_AIA_ART6_HIGH_RISK, EU_AIA_ART6_PROFILING
  scan_severity:     none

  Artifact written to compliance-artifact.json
exit code: 1
```

How to read it, line by line:

1. **`result: CONTROL_FAIL` and exit `1`.** A critical control failed. The five results and their
   exit codes are in [Exit codes](exit-codes.md): `0` pass, `1` control fail, `2` bad input,
   `3` prohibited practice, `4` substantial-modification trap.
2. **`failed_controls`.** These are the ids of the controls that failed. They say *which* rule
   failed, not *why*. The meaning of the two here:

    | Control id | What it means | Where it comes from |
    |---|---|---|
    | `EU_AIA_ART6_HIGH_RISK` | The declared purpose matches an Annex III high-risk area (here, employment). The high-risk obligations apply to the system, so the check fails until you act on them. It is a finding about the system's class, not a bug in the model. | The `intended_purpose` in the manifest. |
    | `EU_AIA_ART6_PROFILING` | The declared purpose contains profiling vocabulary about people (here `applicant`, `recruitment`). Profiling of natural persons means the Art. 6(3) derogation cannot apply, so the system is treated as high-risk. | The `intended_purpose` in the manifest. |

    Other ids you can meet are listed in [Control codes](../concepts/control-codes.md). The common
    ones: `EU_AIA_ART5_UNACCEPTABLE` (a prohibited practice, exit `3`),
    `EU_AIA_ART25_MODIFICATION_TRAP` (exit `4`), `CODE_CORROBORATION_GAP` (the code scan found
    something at or above your `--fail-on` level), `EU_AIA_ART6_3_EXEMPTION_RECORD`
    (only with `--require-exemption-record`), an evaluator id (with `--sample-set`),
    `Art. 9` style ids (a Missing article, after a high-risk acceptance) and `<FRAMEWORK>:<id>`
    (a gated framework). Which ids can appear for your run depends on the flags you passed.
3. **`scan_severity: none`.** The `--scan` ran and found no discrepancy between the declared
   purpose and the code. It is a separate signal from `failed_controls`: here the scan is
   quiet and the control still fails because of the declared purpose.

To see *why* a control failed, ask the rule engine for its rationale. `risk classify` prints one
rationale per rule:

=== "macOS / Linux"
    ```bash
    opencomplai risk classify --system-id hiring-screener \
      --intended-purpose "Rank and screen job applicants for recruitment decisions" --output json
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai risk classify --system-id hiring-screener --intended-purpose "Rank and screen job applicants for recruitment decisions" --output json
    ```

```text
EU_AIA_ART6_HIGH_RISK   passed: false   Use case '...' matches Annex III categories: employment.
EU_AIA_ART6_PROFILING   passed: false   Profiling signals detected in use case: applicant, recruitment.
                                        System is classified as high-risk per Article 6(3).
```

(The two lines are the `rationale` of the failing entries in `rule_results`, shortened.)

Then get the per-article list and the next steps:

=== "macOS / Linux"
    ```bash
    opencomplai gaps          # the per-article Met / Partial / Missing table
    opencomplai recommend     # one remediation file per Missing or Partial row, in ./fixes
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai gaps          # the per-article Met / Partial / Missing table
    opencomplai recommend     # one remediation file per Missing or Partial row, in .\fixes
    ```

`gaps` for this system lists, among others, these rows:

```text
Art. 6   MISSING     rule       EU_AIA_ART6_HIGH_RISK  Use case '...' matches Annex III categories: employment.
Art. 9   MISSING     artifact   risk_register          No conventional documentation/code probe matched for 'risk_register'. Add the expected file ...
Art. 11  MISSING     artifact   technical_documentation_dossier  ...
Art. 4   UNVERIFIED  attestation none                   No attestation recorded. Add one under framework_inputs.EU_AI_ACT.attested ...
```

`Missing` means the evidence is not there (add the file or construct the row names, then re-run).
`Unverified` means the tool cannot decide it: record an attestation in the manifest. `recommend`
turns each Missing or Partial row into a starter file; here it wrote 17 under `fixes/`, such as
`art9-risk_register_entry.md` and `art11-art11_technical_documentation.md`. See [gaps](gaps.md) and
[recommend](recommend.md).

Then decide:

- **The classification is right.** It is a high-risk system, so do the work the gap rows name
  (risk register, technical documentation, logging, oversight, and so on), and have a person record
  the acknowledgement with [`accept`](accept.md). An acceptance record clears only
  `EU_AIA_ART6_HIGH_RISK`. In this example `EU_AIA_ART6_PROFILING` still fails after `accept`, and so
  does every article that is still Missing (`Art. 9`, `Art. 11`, ...), so the check keeps exiting `1`
  until those rows are closed. See [High-risk acceptance](#high-risk-acceptance).
- **The classification is wrong.** Correct `intended_purpose` so it states what the system really
  does, and run `check` again. Do not reword it only to avoid a keyword.

## Checker verdict and acceptance

If the manifest has no `checker_session`, `check` prints a **non-blocking** warning recommending `opencomplai checker` or `opencomplai init --interactive`. When a session is present, human output includes a one-line applicability summary.

A `checker_session.verdict` of `prohibited_practice` fails the check with
`POLICY_BLOCK` (exit `3`, `EU_AIA_ART5_UNACCEPTABLE`); `high_risk_ai_system`
fails it with at least `CONTROL_FAIL` (exit `1`, `EU_AIA_ART6_HIGH_RISK`). The
verdict only ever raises the result: it never replaces `TRAP_DETECTED` or
`VALIDATION_FAIL`. Manifests written by 0.7.0 `opencomplai checker
--write-manifest` hold the verdict in `intended_purpose` instead; `check`
still applies it and warns you to replace `intended_purpose` with what the
system does.

A signed acceptance record committed under `.opencomplai/acceptances/` (written
by [`accept`](accept.md)) stops `EU_AIA_ART6_HIGH_RISK` counting as a failure.
Art. 5 and traps are unaffected, and a record that is stale (the manifest
changed after it was signed), unsigned or tampered is reported on stderr and
does not clear anything.

## Synopsis

=== "macOS / Linux"
    ```bash
    opencomplai check [OPTIONS]
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai check [OPTIONS]
    ```

## Options

| Option | Default | Description |
|---|---|---|
| `--manifest` / `-m` | `system-manifest.json` | Path to the system manifest JSON file. Repeat it for several systems, or pass a glob; see [Several manifests](#several-manifests). |
| `--commit-ref` | `HEAD` | Git commit reference for the assessment. `HEAD` or a value under 7 characters is replaced by the CI commit variable (`GITHUB_SHA`, `CI_COMMIT_SHA`), else `git rev-parse HEAD` in `--repo-root`, else `unresolved`. The resolved value is used everywhere, including the artifact and `gap_report`. |
| `--scan-mode` | `local` | `ci`, `local`, or `airgap`. **Exit-code policy only; it never runs the code scan** (that is `--scan`) and never adds the gap list (that is `--with-gaps`). It matters for one case: a degraded-complete result, which only service-backed mode (`OPENCOMPLAI_API_URL` set) can produce. There `ci` exits `1` and `local` or `airgap` exit `0`. In a local run every value gives the same result and the same exit code. The value is not validated, is not written to `compliance-artifact.json`, and `airgap` does not block network access. See [Three flags that look alike](#three-flags-that-look-alike). |
| `--sample-set` | *(none)* | Path to an `EvalSampleSet` JSON to run the safety / bias / data-leakage evaluators. Its `system_id` must match the manifest. With several manifests the CLI rewrites `system_id` in a per-system copy; see [Several manifests](#several-manifests). |
| `--sign` / `--no-sign` | `--no-sign` | Sign the status artifact with the key in `~/.opencomplai/signing.key` or, when set, `SIGNING_KEY_PRIVATE` (base64 PEM). Exits `2` before doing anything if there is no key. |
| `--sign-if-available` | off | Sign when a key is available; otherwise print a warning and write an unsigned artifact. `--sign` wins when both are given. |
| `--scan` | off | **Runs the code scan.** Runs the opt-in code corroboration scan under `--repo-root`, adds `scan_summary` to the artifact and writes `scan-report.json`. On its own it does not change the exit code; combine it with `--fail-on`. See [scan](scan.md). |
| `--fail-on` | `none` | With `--scan`: fail the check on scan discrepancy severity. One of `none`, `new-major`, `major`, `critical`; the levels are the ones in [scan](scan.md). A detector or scan error fails the check at any level. |
| `--baseline` | *(none)* | With `--scan`: JSON file with `accepted_categories`, the categories `--fail-on new-major` treats as already accepted (see [scan](scan.md)). A file that cannot be read exits `2`. |
| `--emit-evidence` / `--no-emit-evidence` | `--emit-evidence` | With `--scan`: append the `code_corroboration` event to the evidence ledger, or not. |
| `--strict` | off | Exit `2` on unknown top-level keys in the manifest instead of warning and ignoring them. |
| `--with-gaps` | off | **Adds the per-article gap report.** Attaches `gap_report` (Met / Partial / Missing / Unverified per EU AI Act article) to `compliance-artifact.json`. Informational only: it never changes the exit code, and the human output does not print the table (run [`gaps`](gaps.md) for that). Artifact-backed articles are probed under `--repo-root`, as in `gaps`. It does not run the code scan. |
| `--repo-root` | `.` | Repo root for the `--scan` code scan and the `--with-gaps` artifact path probes (Arts. 9/13/14/16/24/43). |
| `--change-context` | *(none)* | Declared reason for this deployment's change, such as `model_retrain`, `purpose_change` or `capability_extension`. A recognised value trips the Article 25 substantial-modification trap (exit `4`) and freezes deployment pending review. See [Exit codes](exit-codes.md). |
| `--target` | manifest | Framework `--with-gaps` and `--gate` assess; repeat for several. Replaces the manifest's `compliance_targets`, else its `compliance_target`. `NIST_AI_RMF` attaches `nist_rmf_report`. Any set other than exactly `EU_AI_ACT` or exactly `NIST_AI_RMF` also attaches `framework_reports`, one report per target. |
| `--gate` | `opencomplai.yaml` | Target framework other than the EU AI Act whose failing rows fail the check; repeat for several. Replaces `gate.frameworks` from `opencomplai.yaml`. See [Gating other frameworks](#gating-other-frameworks). |
| `--gate-fail-on` | `missing` | `missing`, `partial` or `unverified`: which rows of a gated framework fail. `unverified` also fails a row that only an attestation can decide while it has no current attestation; from 0.17.0 it also fails an attested row that no corroborating check backed. Replaces `gate.fail_on` from `opencomplai.yaml`. |
| `--attestations-file` | *(none)* | Read an attestation bundle from this file and merge it into the manifest's `framework_inputs` for this run. Offline. [`attestations pull`](attestations.md) writes one. Replaces `attestations` in `opencomplai.yaml`. See [Attestation bundles](../frameworks/more-packs.md#attestation-bundles). |
| `--attestations-remote` | off | Fetch the attestation bundle from the endpoint configured in `OPENCOMPLAI_DASHBOARD_URL`, with `OPENCOMPLAI_API_KEY`, and merge it the same way. Without this flag, `--attestations-file` or an `attestations` section in `opencomplai.yaml`, no bundle is read and nothing is fetched. If the fetch fails the run goes on with the manifest alone and the artifact records `attestation_bundle: unavailable`. Passing it with `--attestations-file` exits `2`. |
| `--oversight-evidence` | off | Let the Art. 14 human-oversight and agent rows read Met when signed human review records (`agents review`) cover every logged approval-gated action. Without it the records change nothing |
| `--custom-pack` | *(none)* | A custom controls pack, a JSON or YAML file of your own attestation-led controls, to assess as a further framework `CUSTOM_<key>`, next to the targets. Available from 0.16.0. A file that cannot be used exits `2`. See [Custom controls pack](../reference/custom-pack-format.md). |
| `--require-exemption-record` | off | Opt-in. When the manifest's checker session relies on the Art. 6(3) derogation (it lists `provider_art_6_4_registration`) and the repository holds no valid signed `art_6_3_exemption` record, `check` fails with `EU_AIA_ART6_3_EXEMPTION_RECORD` (exit `1`). A record that is absent, unsigned, tampered, untrusted or stale (the manifest or its grounds changed after signing) counts as missing. Without the flag the exit code is unchanged and the `--with-gaps` Art. 49 row only reports the record. Write the record with [`accept --exemption`](accept.md). The record is the provider's own declaration of the grounds; the check does not assess whether the exemption is valid. Wording is product design, flagged `needs_founder_review`. |
| `--oversight-log` | state directory | Oversight log to summarise into the artifact. Default: the oversight log in the OpenComplAI state directory. |
| `--agent-log` | `agent-log.jsonl` | Agent decision log to summarise into the artifact. |
| `--incident-register` | `incident-register.json` next to the manifest, else in `--repo-root`, else in the current folder | Incident register to summarise into the artifact. A given path that does not exist prints a warning. |
| `--output-dir` | `.` | Directory where `compliance-artifact.json` and the scan and eval sidecars are written. With several manifests it holds one directory per system; see [Several manifests](#several-manifests). |
| `--report-junit` | *(none)* | Also write a JUnit XML report of the verdict to this path. With several `--manifest` values each system gets its own file; see [Several manifests](#several-manifests). |
| `--sarif-output` | *(none)* | Also write the check verdict as SARIF 2.1.0 to this path. It is the verdict, not scan evidence. With several `--manifest` values each system gets its own file; see [Several manifests](#several-manifests). |
| `--summary-md` | *(none)* | Also write the Markdown job summary to this path. With several `--manifest` values each system gets its own file; see [Several manifests](#several-manifests). |
| `--output` / `-o` | `human` | Output format: `human` or `json`. |

The three log options feed the `summaries` block of the artifact. The summaries are built
before signing, so a signed artifact covers them. A missing file is not an error, and a
summary that cannot be built is left out with a warning.

With `--scan`, a classification proposal that you confirmed (written by
[`scan --propose`](scan.md#suggesting-a-classification-propose), confirmed by
[`accept --proposal`](accept.md#confirming-a-classification-proposal)) and that names an
Annex III area your declared purpose does not cover adds a `confirmed_proposal:<area>`
row to the scan summary, for example `confirmed_proposal:employment`. The row counts as
`major` under `--fail-on`, so `--fail-on major` and `--fail-on new-major` fail the check
and `--fail-on critical` and `none` do not. A missing, unconfirmed, edited or stale
proposal changes nothing, and the declared purpose stays the source of the
classification.

A proposal is stale when the scanned code or the manifest changed after it was written
and confirmed. `check` then ignores it for the gate (no row, the exit code is the one
you would get without a proposal) and prints one warning on stderr that names
`opencomplai scan --propose`. A proposal written by an older release has no code digest,
so it cannot be compared: it is still used, and `check` prints a one-line hint to run
`scan --propose` again. The state is reported as `proposal_status` in
`scan-report.json`, with one of four values: `confirmed`, `unconfirmed` (the file is
there but no valid confirmation matches it), `stale` and `absent` (no proposal file). It
is not part of the signed `compliance-artifact.json`.

## What the default scan covers

`check --scan` is the default path that the [Annex III detection benchmark](../concepts/annex-iii-benchmark.md) measured: the benchmark's default path has no intent analysis, and the scan maps package and import signals to an Annex III area through a fixed token dictionary. The lead matcher described in the paragraph below is a separate, exit-neutral side channel that runs beside that path. On the benchmark's labelled programs that path reads area 1 (biometrics) and reads areas 2 to 8 poorly or not at all, so a quiet `check --scan` is not evidence that no Annex III area applies. The `--ai-intent` and `--propose` options are options of [`scan`](scan.md), not of `check`: use [`scan --ai-intent`](scan.md) for the intent path, or [`scan --propose`](scan.md#suggesting-a-classification-propose) to get a proposal that a person confirms. A proposal confirmed that way is read by `check --scan` as the paragraph above describes. The declared purpose stays the source of the classification.

When the optional `opencomplai-ai` plugin is installed (`pip install opencomplai-ai`), `check --scan` also lists Annex III area leads: areas 3, 4, 6 and 8, with area 5 at the lowest confidence band and area 7 as a notice only. Without the plugin the command prints one install-hint line and nothing else changes. A lead is a pointer for a person to review, not a finding. It never changes a verdict or `compliance-artifact.json`, and it is listed under `eu_ai_scan.proposal_leads` in `scan-report.json`. The coverage notice is printed and stored under `default_scan_coverage` in the same way as on [`scan`](scan.md). The exit code follows `--fail-on` exactly as before. The rules and the switch `OPENCOMPLAI_LEADS` are described in [leads from the default scan](scan.md#leads-from-the-default-scan).

## Several manifests

Pass `-m` more than once (or a glob such as `-m "systems/*.json"`; the CLI expands
globs itself, so quoting works the same in PowerShell) to check several systems in
one command. Each manifest is run through the normal single-system `check`, in order,
and a failing system never stops the rest.

```bash
opencomplai check -m a.json -m b.json --output-dir out
```

```text
out/
  alpha/compliance-artifact.json     # one directory per system_id
  alpha/sample-set.json              # only with --sample-set
  beta/compliance-artifact.json
  portfolio-summary.json
```

One shared `--sample-set` serves every system. For each system the CLI writes
`<output-dir>/<system_id>/sample-set.json`, the same set with `system_id` set to that
system's id, and that copy is what the child run reads. The file you passed is never
modified. An unreadable or invalid set is reported per system exactly as in a single run.

One manifest describes exactly one system. A manifest with a top-level `systems` key,
or one that is a JSON array, is rejected with exit `2` and nothing is written. Two
manifests with the same `system_id` also exit `2` before anything runs. Directory names
are the `system_id` with every character outside `A-Za-z0-9._-` replaced by `_`.

With `--report-junit`, `--sarif-output` or `--summary-md`, each system gets its own file
named `<stem>.<system_id><ext>` beside the path you gave. The `system_id` goes through the
same character rule as the directory names. A single-manifest run writes the exact path given.

```text
opencomplai check -m a.json -m b.json --report-junit r.xml
# writes r.alpha.xml and r.beta.xml
```

`portfolio-summary.json` is **unsigned and informational**. It has no timestamp:

```json
{
  "kind": "portfolio_summary",
  "schema_version": "1",
  "signed": false,
  "worst_exit_code": 1,
  "systems": [
    {
      "system_id": "alpha",
      "manifest": "a.json",
      "exit_code": 1,
      "result": "control_fail",
      "failed_controls": ["..."],
      "artifact": "alpha/compliance-artifact.json",
      "artifact_sha256": "..."
    }
  ]
}
```

`artifact` and `artifact_sha256` are `null` when a system wrote no artifact (for example
a missing or invalid manifest). The process exits with the **worst severity**, the
numeric maximum of the per-system codes: 4 trap > 3 policy block > 2 validation >
1 control fail > 0 pass. The summary file is the machine interface; with `--output json`
stdout is not a single document because each system also prints. `opencomplai push`
still takes one artifact at a time.

## Environment variables

| Variable | Description |
|---|---|
| `OPENCOMPLAI_API_URL` | When set, `check` orchestrates all services via the gateway API at this URL (service-backed mode). When unset, runs locally. Example: `http://localhost:8080` |
| `OPENCOMPLAI_CHECK_ARGS` | Read by `opencomplai-gha-connector` and `opencomplai-gitlab-connector`, not by `check` itself. Extra `check` flags, shell-style, followed by the connector's own flags and then the command-line flags; malformed text exits `2`. The [GitHub Action](../guides/github-action.md) does not read it; it has an `args` input. |

## Examples

=== "macOS / Linux"
    ```bash
    # Local check with human-readable output (default)
    opencomplai check

    # Run pipeline evaluators against your own model outputs
    opencomplai check --sample-set eval-set.json

    # Assess the EU AI Act and NIST AI RMF side by side, and let NIST AI RMF gate too
    opencomplai check --with-gaps --target EU_AI_ACT --target NIST_AI_RMF --gate NIST_AI_RMF

    # CI: run the code scan, add the per-article gap list, read the verdict as JSON.
    # (--scan-mode ci alone would scan nothing: it only sets the exit-code policy.)
    opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci --output json | jq '{result, failed_controls}'

    # Count the per-article rows that are Missing
    opencomplai check --scan --with-gaps --output json | jq '[.gap_report.articles[] | select(.status=="missing")] | length'

    # Service-backed mode (Docker Compose stack running)
    OPENCOMPLAI_API_URL=http://localhost:8080 opencomplai check

    # Air-gap mode
    opencomplai check --scan-mode airgap
    ```

=== "Windows (PowerShell)"
    ```powershell
    # Local check with human-readable output (default)
    opencomplai check

    # Run pipeline evaluators against your own model outputs
    opencomplai check --sample-set eval-set.json

    # Assess the EU AI Act and NIST AI RMF side by side, and let NIST AI RMF gate too
    opencomplai check --with-gaps --target EU_AI_ACT --target NIST_AI_RMF --gate NIST_AI_RMF

    # CI: run the code scan, add the per-article gap list, read the verdict as JSON.
    # (--scan-mode ci alone would scan nothing: it only sets the exit-code policy.)
    opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci --output json | ConvertFrom-Json | Select-Object result, failed_controls

    # Count the per-article rows that are Missing
    (opencomplai check --scan --with-gaps --output json | ConvertFrom-Json).gap_report.articles | Where-Object status -eq missing | Measure-Object | Select-Object -ExpandProperty Count

    # Service-backed mode (Docker Compose stack running)
    $env:OPENCOMPLAI_API_URL = "http://localhost:8080"; opencomplai check

    # Air-gap mode
    opencomplai check --scan-mode airgap
    ```

## Output

After every run, `compliance-artifact.json` is written to the current directory.
This is the canonical `ScanStatusArtifact` for CI consumption.

**Human output example** (a passing, minimal-risk system):

```text
Evals: no eval sample set supplied (skipped)

Opencomplai Compliance Check
  system_id:    my-model
  commit_ref:   abc1234
  result:       PASS
  duration_ms:  0
  signed:       no (OSS unsigned)

  Artifact written to compliance-artifact.json
```

The `commit_ref` is resolved, never the literal `HEAD`: from the CI commit variable, then `git rev-parse HEAD`, then `unresolved`.

When a control fails, a `failed_controls:` line is added, e.g. for a high-risk
use case:

```text
Opencomplai Compliance Check
  system_id:    hiring
  commit_ref:   abc1234
  result:       CONTROL_FAIL
  duration_ms:  0
  signed:       no (OSS unsigned)
  failed_controls: EU_AIA_ART6_HIGH_RISK

  Artifact written to compliance-artifact.json
```

With `--sample-set`, the `Evals: ...skipped` line is replaced by an
`eval_outcome:` line (`pass`, `warn`, or `fail`).

**JSON output (`ScanStatusArtifact` schema):**

```json
{
  "install_id": "a1b2c3d4-...",
  "system_id": "my-model",
  "commit_ref": "abc1234",
  "result": "pass",
  "failed_controls": [],
  "evidence_hashes": ["sha256:..."],
  "rationale_hash": "sha256:...",
  "duration_ms": 0,
  "pending_verifications_count": 0,
  "signature": null,
  "eval_summary": null
}
```

In local mode `evidence_hashes` lists the SHA-256 digest of the manifest; with `--scan`, the canonical scan report hash and the digest of `scan-report.json`; with `--sample-set`, the digest of `eval-report.json`; service mode lists ledger event ids; see [Evidence](../concepts/evidence.md). The sidecar digests are computed over the file contents with CRLF folded to LF, so on Windows `sha256sum` of the file itself can differ.

`eval_summary` is populated only when `--sample-set` is supplied; `scan_summary` only with
`--scan`; `gap_report` only with `--with-gaps`; `signature` only when `--sign` (or
`--sign-if-available` with a key) is supplied. A field that is `null` in `--output json` was
not asked for, it is not a hidden error. A failed check with `scan_summary: null` and
`gap_report: null` means those flags were not passed (see
[Three flags that look alike](#three-flags-that-look-alike)).
`check` stamps `timestamp` (UTC, `Z` suffix) and `policy_bundle_version`
(`cli-<version>`) when they are unset, then signs last, over the artifact
exactly as written — including the stamped fields, the `--scan --fail-on`
result, the checker verdict and the `--with-gaps` blocks — so
`compliance-artifact.json` verifies against `signing.pub` as-is and
`opencomplai push` keeps the signature. Without a key, `--sign` exits `2`
and writes nothing; use `--sign-if-available` to get an unsigned artifact
and a warning instead.

With `--with-gaps`, the artifact also carries `gap_report` (the EU AI Act, per
article) and, when `NIST_AI_RMF` is a target, `nist_rmf_report`, both exactly as in
earlier releases. When the targets are anything other than exactly `EU_AI_ACT` or
exactly `NIST_AI_RMF`, it adds `framework_reports`: one framework report per target,
in target order, the same shape as the `frameworks` block of
[`gaps --output json`](gaps.md#several-frameworks), with `gated: true` on each gated
framework. Otherwise the key is left out, so the artifact's bytes and signature are
the same as before.

`check` also writes `scan-report.json` / `eval-report.json` sidecars next to
`compliance-artifact.json` whenever a scan (`--scan`) or eval (`--sample-set`)
actually ran — these are what `opencomplai docs generate` picks up
automatically to populate the Annex IV dossier's wired-evidence fields. See
[Annex IV coverage ledger](../concepts/annex-iv-coverage.md).

### Reports for CI

Three options write a report of the verdict next to the artifact, after it has been written:
`--report-junit` (JUnit XML, for a test-results view), `--sarif-output` (SARIF 2.1.0, for code
scanning; it carries the verdict, not scan evidence, so `scan --sarif-output` is the one for
scan findings) and `--summary-md` (Markdown, for a pull request comment or job summary). Each
is optional and independent. With several `--manifest` values, see
[Several manifests](#several-manifests).

The tool records each report file it writes inside the scanned tree in
`.opencomplai/written-files.json`, with the hash of its content. While a recorded file still
matches that hash, the code digest leaves it out, so `--output-dir out` inside the repository
needs no `.ocignore` entry. `tree_dirty` comes from git, so to keep it false, commit the file or list it in `.gitignore`; `.ocignore` only affects the scan inventory and digest. The manifest is a freshness hint, not a security boundary: anyone
who can edit the tree can also record a file they changed. `written-files.json` itself is left
out of the digest. These still make a confirmed proposal read stale on the next run: a report
file produced by another tool, a recorded report file that was edited after the tool wrote it,
and any change to the scanned code or to the system manifest. A report file written by 0.12.0, or recorded nowhere, is counted once more on the run that overwrites it. After the first run that writes the report file (that run records it), run `scan --propose` and `accept --proposal` once.

=== "macOS / Linux"
    ```bash
    opencomplai check --output-dir out --report-junit out/check.xml --sarif-output out/check.sarif --summary-md out/summary.md
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai check --output-dir out --report-junit out/check.xml --sarif-output out/check.sarif --summary-md out/summary.md
    ```

## Gating other frameworks

Only the EU AI Act gates `check` by default. To make another target framework
fail CI as well, list it under `gate` in `opencomplai.yaml` (read from
`--repo-root`) or pass `--gate`:

```yaml
gate:
  frameworks: [NIST_AI_RMF]
  fail_on: missing   # or partial, or unverified
```

`check` then assesses the targets even without `--with-gaps`. A row of a gated
framework fails when it is **Missing**, or **Missing** or **Partial** with
`fail_on: partial` or `unverified`. Rows excluded in the manifest's `framework_inputs` never
fail, and neither do **Unverified** or **Met** rows, except with `fail_on: unverified`:
there a row that only an attestation can decide also fails while it is **Unverified**, that
is while it has no attestation or the one recorded has expired (see
[Attestation bundles](../frameworks/more-packs.md#failing-a-build-on-unattested-rows)).
From 0.17.0, a row that is attested but names a corroborating check reads
**Unverified** when no check ran (no repository root, no report), and fails the same way;
run with the repository root so the check can run.
NIST AI RMF rows never fail on being Unverified. From 0.16.0, a NIST AI RMF
row fails only through a link at `medium` confidence or better: where an article linked
at `low` confidence reads Missing or Partial, the row reads Unverified instead. Failing ids, prefixed
`<FW>:` (e.g. `NIST_AI_RMF:MANAGE 1.3`), follow the EU AI Act ids in
`failed_controls`. The only result a gate changes is `PASS`, which becomes
`CONTROL_FAIL` (exit `1`); a gate never halts the system. With `--with-gaps`,
each gated framework's entry in `framework_reports` has `gated: true`.

A bad gate exits `2` before anything is written: the EU AI Act listed (its
controls already gate), an unknown framework, a framework that is not among
the targets (except `UK_AGENTIC`, see below), or a `fail_on` other than `missing`, `partial` or `unverified`.

`UK_AGENTIC` (beta) gates differently. `--gate UK_AGENTIC` (or `gate.frameworks: [UK_AGENTIC]`)
adds `UK_AGENTIC` as a target by itself, so it needs no `compliance_targets` entry; every other
gated framework must still be a target. Only the fail-capable checks UKA-02 to UKA-05 can fail the
gate: when Missing (`FAIL`), when the check errored, and, with `fail_on: partial` or `unverified`,
when shown as `WARN` (Partial with a warning code). A UK row shown as `PASS` (Partial with no
warning code: declared, not verified) never fails, and the warn-only checks UKA-01 and UKA-06 to
UKA-08 never fail at any level. UK waivers are not available in the beta: an `excluded` entry for a
UK check is rejected when the manifest loads (exit `2`). See
[UK agentic (beta)](../frameworks/uk-agentic.md#gate-the-build-gate-uk_agentic).

## High-risk acceptance

An [acceptance record](accept.md) acknowledges the Art. 6 high-risk classification. It does
not state that the system is compliant and it removes no other obligation, so Missing EU
AI Act rows still fail the check. Without a record, `check` behaves as before. The matrix is also in [Exit codes](exit-codes.md#high-risk-acceptance).

| Case | Exit | `failed_controls` |
|---|---:|---|
| Not accepted (no record) | `1` | `EU_AIA_ART6_HIGH_RISK`, unchanged |
| Accepted, no Missing EU rows | `0` | `EU_AIA_ART6_HIGH_RISK` is gone |
| Accepted, Missing EU rows | `1` | the Missing article ids, such as `Art. 9`; the Art. 6 row is not counted |
| Stale or invalid record (edited manifest, unsigned, tampered, untrusted) | `1` | `EU_AIA_ART6_HIGH_RISK`, with a warning on stderr |

The record clears `EU_AIA_ART6_HIGH_RISK` only. If `EU_AIA_ART6_PROFILING` also failed, it
stays in `failed_controls` and the check keeps exiting `1`.

A prohibited (Article 5) result is always `3`, whatever the record. A valid trap approval
for the same `--change-context`, together with a valid acceptance, replaces exit `4` with
the accepted-path result above and does not halt the system; without both, exit `4` and the
halt are unchanged. An approval alone is not honoured.

## Halt on trap / unresolved HIGH-risk gap

A `TRAP_DETECTED` result, or a HIGH-risk system with an unresolved
corroboration gap (HIGH risk class plus a failed `--scan --fail-on ...`
gate), persists the system as `HALTED_PENDING_REVIEW`. While halted,
`opencomplai docs generate` for that `system_id` refuses outright (exit `4`,
no dossier written, no `--force`). Resume with `opencomplai approve` /
`opencomplai resume` — see
[Halt / resume gate](exit-codes.md#halt-resume-gate-opencomplai-check-opencomplai-docs-generate).

## Exit codes

See [Exit codes](exit-codes.md) for the full table.
