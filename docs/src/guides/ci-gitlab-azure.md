# CI for GitLab and Azure Pipelines

Both templates call `opencomplai check` directly, so the CLI's exit code fails the pipeline
natively, and both publish a JUnit result even when the check fails. They need a
`system-manifest.json` in your repository root (see `opencomplai init`). The scan needs no key.

| Exit code | Meaning |
| --- | --- |
| 0 | pass |
| 1 | control_fail: a required control failed |
| 2 | validation_fail: manifest or input validation error |
| 3 | policy_block: prohibited system |
| 4 | trap_detected: substantial-modification freeze |

GitLab and Azure Pipelines fail the job on exits 1 to 4 without any extra step. The full table is in
[Exit codes](../cli/exit-codes.md).

Both templates run `opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci`, so a
failed check carries a per-article `gap_report` and a scan summary in the artifact. See
[What the check runs](#what-the-check-runs).

## GitLab CI component

[`templates/opencomplai.yml`](https://github.com/Opencomplai/opencomplai/blob/main/templates/opencomplai.yml)
is a GitLab CI/CD component. Include it from a project that hosts it; the project path below is a
placeholder to replace with your own.

```yaml
include:
  - component: $CI_SERVER_FQDN/<GITLAB-GROUP>/<PROJECT>/opencomplai@<VERSION>
    inputs:
      manifest: system-manifest.json
```

| Input | Default | Meaning |
| --- | --- | --- |
| `stage` | `test` | Pipeline stage that runs the job |
| `image` | `python:3.11` | Container image |
| `version` | `0.18.0` | Exact opencomplai release to install; empty installs the latest |
| `manifest` | `system-manifest.json` | Path to the system manifest |
| `targets` | empty | Frameworks to assess, space separated (`--target`); a gated framework must be listed here too |
| `gates` | empty | Frameworks whose failing rows fail the job, space separated (`--gate`) |
| `gate_fail_on` | empty | Which rows of a gated framework fail: `missing`, `partial` or `unverified` (`--gate-fail-on`); empty keeps the CLI default |
| `fail_on` | empty | Discrepancy severity gate: `none`, `new-major`, `major` or `critical` (`--fail-on`); empty keeps the CLI default |
| `extra_args` | empty | Extra arguments for `opencomplai check`, added after `--scan --with-gaps --scan-mode ci` |
| `sarif` | `false` | Also write a SARIF file and keep it as a job artifact |
| `push` | `false` | Run `opencomplai push` when `OPENCOMPLAI_API_KEY` is set |
| `mr_comment` | `false` | Post the Markdown summary as one merge request note |

To publish, add `OPENCOMPLAI_API_KEY` and `OPENCOMPLAI_DASHBOARD_URL` as masked CI/CD variables
(Settings, CI/CD, Variables). The job keeps the JUnit report as a test report and the Markdown summary
as an artifact for 30 days, whether the check passes or fails.

To publish the component to the GitLab CI/CD catalog, copy `templates/opencomplai.yml` into a GitLab
project under the same path (`templates/opencomplai.yml`), add a `README.md`, and release a tag; the
`include:` line above then points at that project. The file needs no change to be published.

### Pack gates and the merge request note

The `targets`, `gates`, `gate_fail_on`, `fail_on` and `mr_comment` inputs are available from 0.18.0.

Name the frameworks to assess with `targets` and the ones that fail the job with `gates`:

```yaml
include:
  - component: $CI_SERVER_FQDN/<GITLAB-GROUP>/<PROJECT>/opencomplai@<VERSION>
    inputs:
      targets: "EU_AI_ACT NIST_AI_RMF"
      gates: "NIST_AI_RMF"
      gate_fail_on: missing
      fail_on: major
      mr_comment: true
```

These inputs become `--target`, `--gate`, `--gate-fail-on` and `--fail-on` of
[`opencomplai check`](../cli/check.md); a gate that is not in `targets` is rejected with exit 2. The component always passes `--with-gaps`,
so the failing pack rows are in the summary.

`mr_comment` is off by default. When it is on, the job posts the Markdown summary written by
`--summary-md` as one note on the merge request and updates that same note on the next run; the
check verdict is the same either way. It needs two things:

- a merge request pipeline, for example `workflow:rules` on `$CI_PIPELINE_SOURCE == "merge_request_event"`;
- a masked CI/CD variable `OPENCOMPLAI_GITLAB_TOKEN`, a project access token with the `api` scope
  (`CI_JOB_TOKEN` cannot post notes).

Without either, the job prints one line saying no note was posted and carries on.

## Azure Pipelines

Copy
[`docs/ci/azure-pipelines.yml`](https://github.com/Opencomplai/opencomplai/blob/main/docs/ci/azure-pipelines.yml)
to `azure-pipelines.yml` in your repository. It sets up Python, installs a pinned release, runs the
same `check` flags as the GitLab component and saves the exit code, publishes the JUnit file with
`PublishTestResults@2`, and then fails the job with the saved exit code. To publish to the dashboard,
add a secret pipeline variable named `OPENCOMPLAI_API_KEY`; it is mapped through `env:` and never
written in the file.

```yaml
# OpenComplAI compliance scan - Azure Pipelines
#
# Copy this file to azure-pipelines.yml in your AI system repository.
# Requires a system-manifest.json in your repo root (see the CLI's own
# `opencomplai init`).
#
# To publish to the dashboard (the scan itself needs no key), add a secret
# pipeline variable:
#   Pipelines -> your pipeline -> Edit -> Variables -> New variable
#   Name:  OPENCOMPLAI_API_KEY
#   Value: the key you issued on the project's page in the dashboard
#   Flags: Keep this value secret
#
# Exit-code contract (opencomplai check):
#   0 = pass             scan passed
#   1 = control_fail     a required control failed
#   2 = validation_fail  manifest or input validation error
#   3 = policy_block     prohibited system
#   4 = trap_detected    substantial-modification freeze
trigger:
  - main

pr:
  - main

pool:
  vmImage: ubuntu-latest

steps:
  - task: UsePythonVersion@0
    displayName: Set up Python
    inputs:
      versionSpec: "3.11"

  - script: pip install --quiet "opencomplai==0.18.0"
    displayName: Install OpenComplAI CLI

  - script: |
      set +e
      opencomplai check \
        --manifest system-manifest.json \
        --scan \
        --with-gaps \
        --scan-mode ci \
        --sign-if-available \
        --report-junit opencomplai-report.xml \
        --summary-md opencomplai-summary.md
      code=$?
      if [ -n "$OPENCOMPLAI_API_KEY" ] && [ "$OPENCOMPLAI_API_KEY" != '$(OPENCOMPLAI_API_KEY)' ]; then
        opencomplai push || echo "opencomplai push failed; the check verdict is unchanged"
      fi
      if [ -f opencomplai-summary.md ]; then
        echo "##vso[task.uploadsummary]$PWD/opencomplai-summary.md"
      fi
      echo "##vso[task.setvariable variable=OC_EXIT]$code"
    displayName: Run OpenComplAI compliance scan
    env:
      # This dashboard's own ingest endpoint: not a secret.
      OPENCOMPLAI_DASHBOARD_URL: https://YOUR-DASHBOARD-HOST/api/ingest
      # Secret pipeline variable; never commit the key itself.
      OPENCOMPLAI_API_KEY: $(OPENCOMPLAI_API_KEY)

  - task: PublishTestResults@2
    displayName: Publish JUnit result
    condition: succeededOrFailed()
    inputs:
      testResultsFormat: JUnit
      testResultsFiles: opencomplai-report.xml

  - script: exit $(OC_EXIT)
    displayName: Fail the job on a failed check
    condition: succeededOrFailed()
```

### Azure Pipelines step template

The steps template is available from 0.18.0.

[`templates/opencomplai-azure-steps.yml`](https://github.com/Opencomplai/opencomplai/blob/main/templates/opencomplai-azure-steps.yml)
is the same job as the file above, as a reusable steps template with parameters. Copy it into your
repository, or into a repository you list under `resources: repositories:`, and call it:

```yaml
steps:
  - template: templates/opencomplai-azure-steps.yml
    parameters:
      manifest: system-manifest.json
      targets: EU_AI_ACT NIST_AI_RMF
      gates: NIST_AI_RMF
      failOn: major
```

| Parameter | Default | Meaning |
| --- | --- | --- |
| `pythonVersion` | `3.11` | Python version for `UsePythonVersion@0` |
| `version` | `0.18.0` | Exact opencomplai release to install; empty installs the latest |
| `manifest` | `system-manifest.json` | Path to the system manifest |
| `targets` | empty | Frameworks to assess, space separated (`--target`) |
| `gates` | empty | Frameworks whose failing rows fail the job (`--gate`) |
| `gateFailOn` | empty | `missing`, `partial` or `unverified` (`--gate-fail-on`) |
| `failOn` | empty | `none`, `new-major`, `major` or `critical` (`--fail-on`) |
| `extraArgs` | empty | Extra arguments for `opencomplai check`, added after `--scan --with-gaps --scan-mode ci` |
| `push` | `false` | Run `opencomplai push` when the secret variable `OPENCOMPLAI_API_KEY` is set |
| `dashboardUrl` | empty | Ingest endpoint used by `push`; not a secret |

The template runs the same `check` flags as the pipeline file (`--scan --with-gaps --scan-mode ci`), publishes the JUnit result even when
the check fails, and fails the job with the CLI exit code. It posts no pull request comment; the
Markdown summary is attached to the run summary.

## What the check runs

Both templates run this check:

```text
opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci
```

`--scan` runs the code scan, `--with-gaps` adds the per-article gap report to the artifact, and `--scan-mode ci`
only sets the exit-code policy (a degraded result exits `1`); it never runs the scan. The GitLab connector job
(`docs/ci/gitlab-ci.yml`) gets the same flags from `OPENCOMPLAI_CHECK_ARGS` under `variables:`.

After a failure, read the rows with `opencomplai gaps` and the next steps with `opencomplai recommend`; see
[Fix a failed check](fix-a-failed-check.md). The [strict reading](#strict-reading) below is the stricter set.

## Strict reading

By default `opencomplai check` has no severity gate and does not require an exemption record. The strict
reading turns on five opt-in flags; it changes no default and no exit code of the CLI itself. The set below is
the same one the GitHub Action applies with its `strict` input.

```bash
OPENCOMPLAI_CHECK_ARGS="--with-gaps --scan --fail-on major --require-exemption-record --sign-if-available"
```

| Flag | What it adds |
| --- | --- |
| `--with-gaps` | Attaches a per-article gap report to the artifact (additive, informational) |
| `--scan` | Scans the repository for AI usage; it also writes a bootstrapped `.ocignore` in the repository root |
| `--fail-on major` | Gates on discrepancy severity: fails when a discrepancy of severity major or higher is found |
| `--require-exemption-record` | Exits 1 when the manifest relies on the Art. 6(3) derogation and no valid signed exemption record exists; it has no effect otherwise |
| `--sign-if-available` | Signs the artifact when a signing key is present; with no key the artifact is unsigned and a warning is printed. `--sign` is the strict form |

`--strict` is a different flag (unknown manifest keys) and is not part of this set.

### GitLab connector

The connector job in
[`docs/ci/gitlab-ci.yml`](https://github.com/Opencomplai/opencomplai/blob/main/docs/ci/gitlab-ci.yml)
reads `OPENCOMPLAI_CHECK_ARGS`, which the template sets to `--scan --with-gaps --scan-mode ci`. Replace it under `variables:` with the strict set (the connector adds its own signing flag):

```yaml
variables:
  OPENCOMPLAI_CHECK_ARGS: "--with-gaps --scan --fail-on major --require-exemption-record --sign-if-available"
```

### GitLab component

The component already passes `--scan`, `--with-gaps`, `--scan-mode ci` and `--sign-if-available`. Put the strict flags in the `extra_args` input (repeating a boolean flag is harmless):

```yaml
include:
  - component: $CI_SERVER_FQDN/<GITLAB-GROUP>/<PROJECT>/opencomplai@<VERSION>
    inputs:
      extra_args: "--with-gaps --scan --fail-on major --require-exemption-record"
```

### Azure Pipelines

The Azure file does not read `OPENCOMPLAI_CHECK_ARGS`. In your own copy, add these continuation lines to the
`opencomplai check` command, which already passes `--scan`, `--with-gaps`, `--scan-mode ci` and
`--sign-if-available` (repeating a boolean flag is harmless):

```bash
  --with-gaps \
  --scan \
  --fail-on major \
  --require-exemption-record \
```

### Other notes

The GitHub Action has its own `strict` input; see [GitHub Action](github-action.md). `--fail-on major` can be
changed per run (`none`, `new-major`, `major` or `critical`). The boolean flags have no negation, so remove a
flag from the line to drop it.
