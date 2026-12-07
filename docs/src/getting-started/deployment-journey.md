# Deployment Journey

The complete path from a fresh install to a CI-gated, dashboard-reporting,
pre-commit-enforced deployment — one canonical sequence, so you don't have to
piece it together from separate guides. Each step links to the deeper
reference doc for that topic.

## 1. Install

```bash
pip install opencomplai
```

This installs the CLI, core rule engine, and SDK with a stable API contract (see
[CHANGELOG](https://github.com/Opencomplai/opencomplai/blob/main/CHANGELOG.md) for
exit-code and artifact-schema guarantees).

Contributing from a checkout instead of PyPI? See
[Installation → Install from source](installation.md#install-from-source) — the
`core`, `cli`, and `sdk-python` packages must be installed together in one command.
If you're changing anything under `docs/checker-widget/`, also regenerate the
committed offline-checker bundle — see
[CONTRIBUTING.md](https://github.com/Opencomplai/opencomplai/blob/main/CONTRIBUTING.md#4-development-setup).

## 2. Initialise and check

```bash
opencomplai init --system-id my-model --intended-purpose "customer support chatbot"
opencomplai check --scan --with-gaps
opencomplai gaps
```

If your system may be high-risk, run the [applicability checker](quick-start.md#say-who-you-are-the-applicability-checker) first (`opencomplai checker --write-manifest system-manifest.json`), because `check` alone classifies only by the words in `intended_purpose`.

`init` creates `system-manifest.json` in the current directory and a signing
keypair under `~/.opencomplai/` on first run. `check` classifies the system
against the EU AI Act, prints a `PASS` / `CONTROL_FAIL` / `POLICY_BLOCK`
verdict, and writes `compliance-artifact.json`. See
[Quick Start](quick-start.md) for the full output of each command, the other
compliance outcomes, and the [exit-code contract](../cli/exit-codes.md).

A bare `check` returns a verdict and the failed control ids. For a real per-article
gap list, run the checker once (`opencomplai checker --write-manifest
system-manifest.json`), then `opencomplai check --scan --with-gaps`,
`opencomplai gaps` and `opencomplai recommend`. The Quick Start walks through each
step and has a [Reading your result](quick-start.md#reading-your-result) section.

## 3. Gate CI on the result

Commit `system-manifest.json` and run the check against it. Do not run `init` in
the pipeline. The GitHub Action is the recommended way:

```yaml
- uses: Opencomplai/opencomplai-action@v1
  with:
    manifest: system-manifest.json
    strict: "true"
```

`strict: "true"` adds `--with-gaps --scan --fail-on major --require-exemption-record
--sign-if-available` and posts the summary on the pull request. A softer gate is
`with-gaps: "true"` plus `args: --scan`. On a high-risk system this exits `1` until every gap
is closed, and `EU_AIA_ART6_PROFILING` never clears in 0.17.0 and 0.18.0, so while you close gaps you can add
`fail-on-error: "false"` to report without failing the job.

In any other CI, install the CLI and run:

```bash
pip install opencomplai
opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci
```

`--scan` runs the code scan and `--with-gaps` adds the per-article gap report;
`--scan-mode` (`ci`, `local` or `airgap`) only sets the exit-code policy and never
runs the scan. A non-zero exit fails the step automatically. See
[First Project](first-project.md) for a full worked GitHub Actions example
(including uploading `compliance-artifact.json` as a build artifact),
[GitHub Action](../guides/github-action.md) for every Action input, and
[CI integration](../guides/ci-integration.md) for ready-to-paste GitHub
Actions / GitLab CI snippets that also push results to the dashboard.

## 4. Optional: push results to the dashboard

To report scan results to the Premium Dashboard instead of (or alongside)
gating CI locally, sign the artifact and push it:

```bash
opencomplai check --sign
opencomplai push
```

`push` reads `OPENCOMPLAI_API_KEY` and `OPENCOMPLAI_DASHBOARD_URL` from the
environment — mint the key on the dashboard's `/connect` page (Projects →
your project → Connect), which also generates the matching CI snippets. See
[CI integration](../guides/ci-integration.md) for the full connector setup.

## 5. Enforce locally with pre-commit

Add Opencomplai's hooks to your own `.pre-commit-config.yaml` so the quick
scan (or the full gate, once you have a manifest) runs on every commit:

```yaml
repos:
  - repo: https://github.com/Opencomplai/opencomplai
    rev: v0.19.0
    hooks:
      - id: opencomplai-quick-scan   # discovery only, never fails the commit
      # - id: opencomplai-check      # full EU AI Act gate — requires system-manifest.json
```

See [Pre-commit integration](../guides/pre-commit.md) for what each hook
runs and how to verify it in your own environment.

## 6. Self-hosted: full Docker Compose stack

For the full platform — Evidence Vault, Documentation Generator, and
service-backed workflows including the `TRAP_DETECTED` substantial-modification
check — run the reference Docker Compose stack instead of the local CLI engine:

```bash
git clone https://github.com/Opencomplai/opencomplai
cd opencomplai
cp infra/compose/.env.example infra/compose/.env
docker compose -f infra/compose/docker-compose.yml up --build -d
```

Set `POSTGRES_PASSWORD` in `infra/compose/.env` before starting — the stack
refuses to start without it. See
[Deployment Quickstart](../deployment/quickstart.md) for migrations, service
ports, health checks, and air-gap mode.

## Next steps

- CLI reference: [check](../cli/check.md) · [init](../cli/init.md) · [exit codes](../cli/exit-codes.md)
- Extending rules: [Adding Rules](../contributing/adding-rules.md)
- Not sure which EU AI Act obligations apply? [EU AI Act Checker](eu-ai-act-checker.md)
