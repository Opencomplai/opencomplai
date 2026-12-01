# Performance

How long a check takes, what makes it slower, and how to keep it quick in CI. For the full CI setup
see [CI integration](ci-integration.md).

## Minimal GitHub Actions step

The [GitHub Action](github-action.md) is the shortest route:

```yaml
- uses: Opencomplai/opencomplai-action@v1
  with:
    manifest: system-manifest.json
    strict: "true"
```

On a high-risk system this exits `1` until every gap is closed, and `EU_AIA_ART6_PROFILING` never
clears in 0.17.0 and 0.18.0, so while you close gaps you can add `fail-on-error: "false"` to report without
failing the job.

With the plain CLI, commit your `system-manifest.json` (it is written once by `opencomplai init`) and run:

```yaml
- name: Compliance check
  run: |
    pip install opencomplai
    opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci
```

Exit code 0 means pass. Non-zero means fail (see [Exit codes](../cli/exit-codes.md)). What the flags do:

- `--scan` runs the code scan. `--with-gaps` adds the per-article gap report to the artifact.
- `--scan-mode ci` only sets the exit-code policy (a degraded result exits `1`). It never scans.

## Upload the compliance artifact

`check` writes `compliance-artifact.json` itself, so there is nothing to capture from stdout:

```yaml
- name: Compliance check
  run: opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci

- name: Upload compliance artifact
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: compliance-artifact
    path: |
      compliance-artifact.json
      scan-report.json
```

`scan-report.json` is written when `--scan` ran. The step is `if: always()` so the evidence is kept
when the check fails.

## Cache the install

The install is the part worth caching. Let `setup-python` cache pip:

```yaml
- uses: actions/setup-python@v6
  with:
    python-version: "3.11"
    cache: pip
- run: pip install "opencomplai==0.18.0"
```

Pin the release so a run is reproducible. Do not cache `~/.opencomplai`: it holds your signing key.
In CI, give the key through `SIGNING_KEY_PRIVATE` (see [CI integration](ci-integration.md#any-other-ci-platform)).

## Service-backed mode in CI

If you run the Docker Compose stack as a CI service, set `OPENCOMPLAI_API_URL` and the same command
orchestrates the services instead of running locally:

```yaml
services:
  opencomplai:
    image: ghcr.io/opencomplai/opencomplai-enterprise/gateway-api:<version>
    ports: ["8080:8080"]
    env:
      POSTGRES_PASSWORD: ${{ secrets.POSTGRES_PASSWORD }}

steps:
  - name: Compliance check (service-backed)
    env:
      OPENCOMPLAI_API_URL: http://localhost:8080
    run: opencomplai check --manifest system-manifest.json --scan-mode ci --sign-if-available
```

Replace `<version>` with a published tag; see [Supply Chain](../security/supply-chain.md) for which tags
exist and how to verify the signature. If the service cannot be reached the check exits `3`.

## How long it takes

Measured with `opencomplai==0.17.0` on a Windows 11 laptop, local mode, wall clock for the whole
command (Python start-up included):

| Run | Time |
|---|---|
| `check` on an empty project | about 1.2 s |
| `check --scan --with-gaps` on an empty project | about 1.7 s |
| `check --scan --with-gaps` on a repository of 77 Python files | about 9 to 11 s |

So the rule check is cheap and the code scan scales with the size of the repository. Your numbers will
differ with hardware and repository. Service-backed timings were not measured here.

## Keep the scan quick

- Review the `.ocignore` that the first `--scan` writes in the repository root. Excluding build output,
  vendored code and test data cuts the time most. See
  [`.ocignore` scan configuration](../getting-started/scanner.md#ocignore), which also gives a CI preset of
  inventory limits.
- Run the full scan on pull requests and on `main`, not on every local commit. For a local hook,
  `opencomplai-quick-scan` (see [Pre-commit](pre-commit.md)) is a discovery-only scan that never gates.
- Skip the scan only for a quick verdict. Without `--scan` and `--with-gaps` the artifact has no gap
  report, so a failure will show only the control IDs (see
  [Common Issues](../troubleshooting/common-issues.md#my-check-failed-but-shows-no-details-gap_report-is-null)).
- Check several systems in one command with repeated `--manifest`; see
  [`check`](../cli/check.md#several-manifests).
