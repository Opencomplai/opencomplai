# GitHub Action

The composite Action, published on the [GitHub Marketplace](https://github.com/marketplace/actions/opencomplai-check) from [`Opencomplai/opencomplai-action`](https://github.com/Opencomplai/opencomplai-action), runs [`opencomplai check`](../cli/check.md)
on a system manifest, posts the result as one sticky pull request comment, keeps the
`compliance-artifact.json` as a workflow artifact, optionally uploads the SARIF verdict to code
scanning, and fails the job when the check fails.

The Action reports what the check found. It does not certify anything and is not legal advice.

For a workflow you copy and edit yourself, built on the connector scripts, see
[CI integration](ci-integration.md). This page covers the Action only.

## Usage

```yaml
name: compliance
on: pull_request

permissions:
  contents: read
  pull-requests: write # sticky comment
  security-events: write # only with upload-sarif: "true"

jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7
      - uses: Opencomplai/opencomplai-action@<40-hex commit SHA> # v1
        with:
          manifest: system-manifest.json
          strict: "true" # scan + per-article gap report + gates, see Strict preset
          # version: <release>   # optional; defaults to the release pinned in action.yml
```

Pin every `uses:` to a full commit SHA with a trailing version comment. The Action installs
`opencomplai` through `uvx` at one exact release, pinned with `==`, so a run is reproducible.
The `v1` tag moves to each compatible release; the SHA is what keeps your workflow reproducible.
If you prefer the moving tags, write the Action as `Opencomplai/opencomplai-action@v1` and the
checkout as `actions/checkout@v7`, as the other pages do so that their snippets paste as they are; the
inputs are the same. Replace `<40-hex commit SHA>` with the commit that the `v1` tag points to in the
[Action repository](https://github.com/Opencomplai/opencomplai-action).

On a high-risk system this exits `1` until every gap is closed, and `EU_AIA_ART6_PROFILING` never
clears in 0.17.0 and 0.18.0, so while you close gaps you can add `fail-on-error: "false"` to report without
failing the job.

!!! warning "Without `strict` the Action runs a bare check"
    With only `manifest`, the Action runs `opencomplai check` with no `--scan` and no `--with-gaps`. A failure
    then shows the control IDs in the comment and `gap_report` is `null` in the artifact. For the per-article
    gap list, set `strict: "true"` (the recommended setting, see [Strict preset](#strict-preset)), or the softer
    `with-gaps: "true"` plus `args: --scan`. After a failure, `opencomplai gaps` and `opencomplai recommend`
    give the per-article status and the next steps; see [Fix a failed check](fix-a-failed-check.md).

## Inputs

| Input | Default | Meaning |
|---|---|---|
| `manifest` | `system-manifest.json` | Path to the system manifest. |
| `version` | the release current when the Action was published; see `action.yml` | Exact `opencomplai` release, installed with `uvx --from opencomplai==<version>`. |
| `install-from` | empty | Path or package spec that replaces the pinned release, for testing a checkout. |
| `with` | empty | Extra `uvx --with` specs, one per line. |
| `args` | empty | Extra [`check`](../cli/check.md) arguments, split on whitespace, for example `--change-context model_retrain`. See [Passing extra check flags](#passing-extra-check-flags). |
| `comment` | `true` | Post or update one sticky comment on pull request events. |
| `upload-sarif` | `false` | Upload the SARIF verdict to code scanning. |
| `upload-artifact` | `true` | Upload `compliance-artifact.json` as a workflow artifact. |
| `artifact-name` | `compliance-artifact-<commit sha>` | Name of the uploaded artifact. Must be unique within a workflow run. |
| `sign` | `false` | Sign the artifact when a signing key is in the environment (`--sign-if-available`). |
| `with-gaps` | `false` | Add the per-article gap report to the artifact (`--with-gaps`). |
| `strict` | `false` | Apply the [strict preset](#strict-preset): `--with-gaps --scan --fail-on major --require-exemption-record --sign-if-available`. |
| `fail-on-error` | `true` | Fail the job when `check` exits non-zero. |
| `github-token` | `github.token` | Token used to post the comment. |

## Outputs

| Output | Meaning |
|---|---|
| `exit-code` | Exit code of `opencomplai check`. |
| `summary-file` | Markdown summary, starting with the sticky comment marker. |
| `sarif-file` | SARIF file path, empty when none was written. |
| `artifact-file` | Path of `compliance-artifact.json`, empty when none was written. |

The Action itself always completes the `check` step; the job fails in a later step when
`fail-on-error` is `true` and `exit-code` is not `0`. Read `exit-code` in a later step to act on
the result yourself.

## Exit codes

The job fails with the exit code of `check` when `fail-on-error` is `true`. The codes are the CLI's;
the full table is in [Exit codes](../cli/exit-codes.md).

| Code | Meaning |
|---|---|
| `0` | No gate failure. |
| `1` | A control failed, for example a high-risk classification that is not accepted. |
| `2` | Validation failed: a bad manifest or a missing input. |
| `3` | Policy block: a prohibited practice. |
| `4` | Modification trap: halted for human review. |

## Strict preset

`strict: "true"` turns on the strict reading of a high-risk system with one input. It adds these
[`check` flags](../cli/check.md#options), each once:

```text
--with-gaps --scan --fail-on major --require-exemption-record --sign-if-available
```

```yaml
      - uses: Opencomplai/opencomplai-action@<40-hex commit SHA> # v1
        with:
          strict: "true"
```

- What the flags do: `--with-gaps` adds the per-article gap report to the artifact, `--scan` runs the code
  scan, `--fail-on major` fails the check on a scan discrepancy of severity major or higher,
  `--require-exemption-record` is described below, and `--sign-if-available` signs when a key is present.
  None of them is `--scan-mode`, which only sets the exit-code policy and is not part of the preset.
- A flag you set through `args`, `sign` or `with-gaps` wins and is never passed twice. For
  example `args: --fail-on critical` replaces `--fail-on major`, and `args: --no-sign` skips
  `--sign-if-available`.
- `--scan` and `--require-exemption-record` have no negation flag, so `args` cannot turn them
  off. Set `strict: "false"` (the default) to drop the preset.
- `--scan` bootstraps an `.ocignore` file in the repository root.
- `--require-exemption-record` only takes effect when the manifest relies on the Art. 6(3)
  derogation: it then exits 1 unless a valid signed exemption record exists.
- Signing stays optional. `--sign-if-available` writes the artifact unsigned with a warning
  when no signing key is present; add `args: --sign` for strict signing.
- The preset adds gates and never relaxes one. Exit codes and the CLI defaults are unchanged.
- `OPENCOMPLAI_CHECK_ARGS` is not read by this Action, so the override route is `args`.

## Passing extra check flags

Use the `args` input for any other [`check` option](../cli/check.md#options):

```yaml
      - uses: Opencomplai/opencomplai-action@<40-hex commit SHA> # v1
        with:
          args: --scan --fail-on major --strict
```

`OPENCOMPLAI_CHECK_ARGS` is read by the connector scripts (`opencomplai-gha-connector` and
`opencomplai-gitlab-connector`), see [CI integration](ci-integration.md) and the
[`check` environment variables](../cli/check.md#environment-variables). It is not read by
this Action: set `args` instead.

## Pack gates

Pass the framework flags through `args` to gate on a pack. The sticky pull request comment is the
Markdown summary of that same run, so the failing pack rows appear in it when the run carries the gap
report (`--with-gaps`), and the job fails with exit `1` when a gated row fails. No extra step is needed.

```yaml
      - uses: Opencomplai/opencomplai-action@<40-hex commit SHA> # v1
        with:
          with-gaps: "true"
          args: --target EU_AI_ACT --target NIST_AI_RMF --gate NIST_AI_RMF --gate-fail-on missing
```

A gated framework must also be a `--target`. GitLab and Azure Pipelines take the same flags as inputs;
see [CI for GitLab and Azure Pipelines](ci-gitlab-azure.md).

## Evidence artifact and signing

Each run uploads `compliance-artifact.json` as one workflow artifact named by `artifact-name`
(default `compliance-artifact-<commit sha>`), retained 90 days. It is uploaded even when the gate
fails. Set `upload-artifact: "false"` to skip it. When the Action runs more than once in a workflow,
give each call its own `artifact-name`.

Signing needs the `sign` input set to `"true"` and a signing key in the job environment
(`SIGNING_KEY_PRIVATE`, from a secret). Without a key the artifact is written unsigned and the check
warns. Passing `--sign` through `args` is strict: a missing key then fails the check with exit `2`.

## Permissions

- `contents: read` to check out the repository.
- `pull-requests: write` for the comment. A pull request from a fork has a read-only token: the
  comment is skipped with a warning and the gate result is unchanged.
- `security-events: write` for the SARIF upload.
