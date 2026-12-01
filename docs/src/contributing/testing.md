# Testing

Opencomplai uses `pytest` for Python tests and `pnpm test` (vitest) for the Node.js gateway service. This page covers how to run the test suite, where tests live, and what to write for new contributions. Set up first with [Development Setup](development-setup.md).

---

## Python tests

### Run all Python tests

=== "macOS / Linux"
    ```bash
    uv run pytest packages/
    ```

=== "Windows (PowerShell)"
    ```powershell
    uv run pytest packages/
    ```

### Run tests for a specific package

=== "macOS / Linux"
    ```bash
    uv run pytest packages/core/
    uv run pytest packages/cli/
    uv run pytest packages/sdk-python/
    uv run pytest packages/ai/
    uv run pytest services/risk-engine services/evidence-vault services/doc-generator services/egress-proxy
    ```

=== "Windows (PowerShell)"
    ```powershell
    uv run pytest packages/core/
    uv run pytest packages/cli/
    uv run pytest packages/sdk-python/
    uv run pytest packages/ai/
    uv run pytest services/risk-engine services/evidence-vault services/doc-generator services/egress-proxy
    ```

### Run a specific test file

=== "macOS / Linux"
    ```bash
    uv run pytest packages/core/tests/test_engine.py -v
    ```

=== "Windows (PowerShell)"
    ```powershell
    uv run pytest packages/core/tests/test_engine.py -v
    ```

The last line should read `9 passed`.

### Run with coverage

=== "macOS / Linux"
    ```bash
    uv run pytest packages/core --cov=opencomplai_core --cov-report=term-missing
    uv run pytest packages/cli --cov=opencomplai_cli --cov-report=term-missing
    ```

=== "Windows (PowerShell)"
    ```powershell
    uv run pytest packages/core --cov=opencomplai_core --cov-report=term-missing
    uv run pytest packages/cli --cov=opencomplai_cli --cov-report=term-missing
    ```

`--cov` takes the importable module name, not a folder.

---

## Test layout

Each package keeps its tests in a `tests/` folder next to `src/`, as `test_<topic>.py`. The files are
named after the module or command they cover:

```
packages/
  core/
    src/opencomplai_core/     source
    tests/
      test_engine.py          the rule engine and the four rules
      test_acceptance.py      one file per module or feature, and many more
  cli/
    src/opencomplai_cli/
    tests/
      test_accept_cmd.py      one file per command or feature
  sdk-python/
    src/opencomplai/
    tests/
      test_sdk.py             the public API
      test_runtime_reporter.py
  ai/
    tests/                    includes the benchmark under tests/benchmark/
services/<name>/tests/        service tests
```

Look for an existing file on the same topic before you add a new one; most features already have one.

---

## Writing tests for a new rule

When you add a rule, add tests to `packages/core/tests/test_engine.py`. Use the `_make_input` helper pattern. This example checks the existing `EU_AIA_ART6_HIGH_RISK` rule; use your own rule id:

```python
from opencomplai_core.engine import assess
from opencomplai_core.models import AssessmentInput, ModelMetadata


def _make_input(use_case: str, answers: dict | None = None) -> AssessmentInput:
    return AssessmentInput(
        model=ModelMetadata(
            name="test-model",
            version="1.0",
            modality="text",
            use_case=use_case,
            deployment_context="test",
        ),
        answers=answers or {},
    )


def test_my_rule_passes():
    result = assess(_make_input("customer support chatbot"))
    rule = next(r for r in result.rule_results if r.rule_id == "EU_AIA_ART6_HIGH_RISK")
    assert rule.passed


def test_my_rule_fails():
    result = assess(_make_input("automated credit scoring for retail lending"))
    rule = next(r for r in result.rule_results if r.rule_id == "EU_AIA_ART6_HIGH_RISK")
    assert not rule.passed
    assert "Annex III" in rule.rationale  # verify the rationale is informative
```

---

## Writing tests for a new CLI command

Use `typer.testing.CliRunner`:

```python
from typer.testing import CliRunner
from opencomplai_cli.main import app

runner = CliRunner()


def test_validate_manifest_valid(tmp_path):
    manifest = tmp_path / "manifest.json"
    manifest.write_text('{"system_id":"x","intended_purpose":"p","compliance_target":"EU_AI_ACT","high_risk_presumption":false,"commit_ref":"HEAD"}')
    result = runner.invoke(app, ["validate-manifest", str(manifest)])
    assert result.exit_code == 0
    assert "valid" in result.output


def test_validate_manifest_missing_file(tmp_path):
    result = runner.invoke(app, ["validate-manifest", str(tmp_path / "missing.json")])
    assert result.exit_code == 2
```

---

## Node.js tests (gateway-api)

=== "macOS / Linux"
    ```bash
    cd services/gateway-api
    pnpm test
    ```

=== "Windows (PowerShell)"
    ```powershell
    cd services/gateway-api
    pnpm test
    ```

The gateway-api uses vitest (`pnpm test` runs `vitest run`). Test files are `*.test.ts` under `services/gateway-api/src/tests/`.

---

## CI matrix

Tests run automatically on every pull request. The workflows you will meet most:

| Workflow | Scope | What it runs |
|---|---|---|
| `ci-python.yml` | All Python packages and services | `uv sync --locked --all-packages`, `ruff check .`, `ruff format --check .`, the mypy gate, `pytest` per package and for the services, a local `opencomplai check`, and the wheel smoke test |
| `ci-node.yml` | `services/gateway-api` | `pnpm lint`, `pnpm format:check`, `pnpm exec tsc --noEmit`, `pnpm test`, `pnpm build` |
| `ci-docker.yml` | Docker Compose build and health check; Trivy scan of the five service images on pull requests and weekly | `docker compose build`, `up -d`, health wait, Trivy |
| `docs-build.yml` | Documentation | a strict MkDocs build |
| `dco.yml` | Commit sign-off | every commit needs a `Signed-off-by:` line (`git commit -s`) |

All of them must be green before a maintainer applies a pull request. Run `uv run ruff check .`,
`uv run ruff format --check .` and the tests of the package you touched before you push.

The test suites import from source, so they cannot see a module, dependency or data file
the published wheels fail to ship. `bash scripts/smoke_wheel_install.sh` covers that: it
builds the core, CLI and SDK wheels, installs only those into a clean venv and runs
`--version` (which must equal the wheel's own version), `init`, a signed
`check --with-gaps` (EU AI Act and NIST AI RMF targets, checking
`framework_reports`, `gap_report` and `nist_rmf_report`), `verify` on that artifact, an offline `docs generate` and a
`check --gate NIST_AI_RMF` that must fail, from outside the repo. A failing step prints
`SMOKE FAIL step=<name>`. It needs `uv` and network access (it resolves the newest `typer` from PyPI) and runs
on Linux and Git Bash on Windows. It also runs `--version` from a `uv tool` install and a
`pipx` install of the same wheels, so the meta-package's own executable is covered.

`bash scripts/smoke_pypi_release.sh <version>` is the post-publish check. It installs
`opencomplai` and `opencomplai-ai` at that version from the index, then runs the first-run
path, a classification proposal and its acceptance, a scan-backed `check`, and the `export`
and `verify` steps (including a tampered file and a signed package). It needs network access
to the index; `SMOKE_PIP_ARGS` takes extra pip arguments, such as paths of locally built wheels.
A base-image digest bump also needs the Trivy record refreshed; see [supply chain](../security/supply-chain.md).

---

## Pre-commit hooks

The project uses `pre-commit` to run checks before each commit. Install once:

=== "macOS / Linux"
    ```bash
    pre-commit install
    ```

=== "Windows (PowerShell)"
    ```powershell
    pre-commit install
    ```

The hooks in `.pre-commit-config.yaml` run `ruff` (with `--fix`) and `ruff-format`, trailing-whitespace and end-of-file fixes, YAML and TOML checks, a merge-conflict check, a private-key check and a 500 KB file-size limit. They run on changed files at commit time. Run them on everything:

=== "macOS / Linux"
    ```bash
    pre-commit run --all-files
    ```

=== "Windows (PowerShell)"
    ```powershell
    pre-commit run --all-files
    ```
