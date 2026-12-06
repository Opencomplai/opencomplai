# Integration Examples

All CI examples run the check against a committed `system-manifest.json`. Create it
once with `opencomplai init` and `opencomplai checker --write-manifest
system-manifest.json` (see the [Quick Start](../getting-started/quick-start.md)),
commit it, and do not run `init` in the pipeline: it would replace your manifest
with a fresh one that has no checker session.

## GitHub Actions compliance gate

The Action is the recommended way. It runs the check, posts the result on the pull
request, and keeps `compliance-artifact.json` as a workflow artifact:

```yaml
# .github/workflows/compliance.yml
name: EU AI Act compliance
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
`with-gaps: "true"` plus `args: --scan`. The job fails on exit code `1`
(`CONTROL_FAIL`) and above. On a high-risk system this exits `1` until every gap is closed, and
`EU_AIA_ART6_PROFILING` never clears in 0.17.0 and 0.18.0, so while you close gaps you can add
`fail-on-error: "false"` to report without failing the job. See
[GitHub Action](../guides/github-action.md) for every input.

Without the Action, install the CLI and run it:

```yaml
jobs:
  compliance:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7

      - name: Install Opencomplai
        run: pip install opencomplai

      - name: Run compliance check
        run: opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci

      - name: Upload compliance artifact
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: compliance-artifact
          path: compliance-artifact.json
```

`--scan` runs the code scan and `--with-gaps` adds the per-article gap report;
`--scan-mode ci` only sets the exit-code policy and never runs the scan. When the
step fails, run `opencomplai gaps` and `opencomplai recommend` locally to see what to
fix.

## GitLab CI compliance gate

```yaml
# .gitlab-ci.yml
compliance:
  stage: test
  image: python:3.11-slim
  script:
    - pip install opencomplai
    - opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci
  artifacts:
    when: always
    paths:
      - compliance-artifact.json
```

For ready-made connector scripts that also post results, see
[CI integration](../guides/ci-integration.md).

## Pre-commit hook (block commits on compliance failure)

Use the hooks the repository publishes. `opencomplai-quick-scan` is discovery only and
never fails a commit; `opencomplai-check` is the full gate and needs a committed
`system-manifest.json`:

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/Opencomplai/opencomplai
    rev: v0.18.1
    hooks:
      - id: opencomplai-quick-scan
      # - id: opencomplai-check
```

`opencomplai-check` runs a plain `opencomplai check`: the rule engine and the checker
verdict, without the code scan. Add `args: [--scan]` to the hook to scan on every
commit. See [Pre-commit integration](../guides/pre-commit.md).

## Python project: call `assess` in unit tests

```python
# tests/test_compliance.py
import pytest
from opencomplai import assess, AssessmentInput, ModelMetadata
from opencomplai_core.models import RiskLevel


@pytest.fixture
def model_input():
    return AssessmentInput(
        model=ModelMetadata(
            name="my-model",
            version="1.0",
            modality="text",
            use_case="customer support chatbot",
            deployment_context="test",
        )
    )


def test_model_is_not_high_risk(model_input):
    result = assess(model_input)
    assert result.risk_level != RiskLevel.HIGH, (
        f"Model unexpectedly classified as HIGH risk. "
        f"Failed rules: {[r.rule_id for r in result.rule_results if not r.passed]}"
    )


def test_all_rules_pass(model_input):
    result = assess(model_input)
    failed = [r for r in result.rule_results if not r.passed]
    assert not failed, f"Failing rules: {[r.rule_id for r in failed]}"
```

`assess` classifies from the use-case text only. It does not read the manifest's
checker verdict, scan code or build a gap report; the CLI check does.

## Docker Compose + CLI: one-command local check

=== "macOS / Linux"
    ```bash
    # Start the full stack once
    docker compose -f infra/compose/docker-compose.yml up -d

    # Run checks against it repeatedly
    OPENCOMPLAI_API_URL=http://localhost:8080 opencomplai check
    ```

=== "Windows (PowerShell)"
    ```powershell
    # Start the full stack once
    docker compose -f infra/compose/docker-compose.yml up -d

    # Run checks against it repeatedly
    $env:OPENCOMPLAI_API_URL = "http://localhost:8080"
    opencomplai check
    ```

The stack retains evidence in a PostgreSQL volume across runs.

## Makefile integration

```makefile
.PHONY: compliance gaps

compliance:
	opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci

gaps:
	opencomplai gaps
	opencomplai recommend --output ../fixes
```

`make compliance` gates; `make gaps` prints the gap list and writes the remediation
templates outside the repository, so they do not count as evidence. The manifest is
a committed file, so the Makefile has no rule to create it.
