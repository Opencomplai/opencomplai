# Development Setup

Set up Opencomplai for local development. The project is a Python monorepo managed with one `uv` workspace (one virtual environment for every package and service), with a Node.js service (`gateway-api`) managed with `pnpm`, and an optional Docker Compose stack for integration work. The rules for contributing, such as branches, commit sign-off and the CLA, are in [CONTRIBUTING.md](https://github.com/Opencomplai/opencomplai/blob/main/CONTRIBUTING.md).

!!! note "Windows developers"
    Development setup is primarily tested on macOS/Linux. Windows support via
    WSL2 is recommended for the full dev workflow (especially `bootstrap.sh` and
    shell scripts under `sync/`).

## Prerequisites

| Tool | Version | Install |
|---|---|---|
| Python | 3.11+ (`.python-version` says 3.11) | [python.org](https://www.python.org/) |
| uv | Latest | `pip install uv` or [docs.astral.sh/uv](https://docs.astral.sh/uv/) |
| Node.js | 24 LTS | [nodejs.org](https://nodejs.org/) |
| pnpm | 9+ | `npm install -g pnpm` |
| Docker | 24+, only for the Compose stack | [docs.docker.com](https://docs.docker.com/get-docker/) |
| pre-commit | Latest | `pip install pre-commit` |
| Git | 2.20+ | [git-scm.com](https://git-scm.com/) |

## 1. Clone the repository

=== "macOS / Linux"
    ```bash
    git clone https://github.com/Opencomplai/opencomplai
    cd opencomplai
    ```

=== "Windows (PowerShell)"
    ```powershell
    git clone https://github.com/Opencomplai/opencomplai
    cd opencomplai
    ```

## 2. One-command bootstrap

=== "macOS / Linux"
    ```bash
    ./sync/bootstrap.sh
    ```

=== "Windows (PowerShell)"
    ```powershell
    # Bash-only script — use WSL2 or Git Bash, or follow manual setup below
    ./sync/bootstrap.sh
    ```

This script:

1. Checks Python 3.11+ and Node.js 24+, installs `uv` if it is missing, and enables `pnpm` through `corepack`.
2. Runs `uv sync --all-packages`, which creates `.venv` and installs every package and service of the workspace in editable mode.
3. Runs `pnpm install --frozen-lockfile`.
4. Installs the `pre-commit` hooks, if `pre-commit` is installed.
5. Runs `sync/doctor.py`, which reports what is missing.

It ends with `Bootstrap complete.` If any step fails, fix what it reports and run it again.

## 3. Manual setup (if bootstrap fails)

### Python packages

This is the same command CI runs. It installs `opencomplai-core`, `opencomplai-cli`, `opencomplai-ai`, the SDK (`opencomplai`) and the four Python services, with the locked dependency versions:

=== "macOS / Linux"
    ```bash
    uv sync --locked --all-packages
    ```

=== "Windows (PowerShell)"
    ```powershell
    uv sync --locked --all-packages
    ```

Check it worked: `uv run opencomplai --version` prints the version of the checkout.

### Node.js (gateway-api)

`pnpm` works from the repository root, where `pnpm-workspace.yaml` lists the Node.js package:

=== "macOS / Linux"
    ```bash
    pnpm install --frozen-lockfile
    ```

=== "Windows (PowerShell)"
    ```powershell
    pnpm install --frozen-lockfile
    ```

### pre-commit hooks

=== "macOS / Linux"
    ```bash
    pre-commit install
    ```

=== "Windows (PowerShell)"
    ```powershell
    pre-commit install
    ```

## 4. Run the test suite

### Python

=== "macOS / Linux"
    ```bash
    # Everything: packages, services, tools and api (slow)
    uv run pytest

    # Specific package
    uv run pytest packages/core
    uv run pytest packages/cli
    uv run pytest packages/sdk-python
    uv run pytest packages/ai
    ```

=== "Windows (PowerShell)"
    ```powershell
    # Everything: packages, services, tools and api (slow)
    uv run pytest

    # Specific package
    uv run pytest packages/core
    uv run pytest packages/cli
    uv run pytest packages/sdk-python
    uv run pytest packages/ai
    ```

Start with one package, for example `uv run pytest packages/core/tests/test_engine.py`, and expect
`9 passed`. The services have their own tests: `uv run pytest services/risk-engine services/evidence-vault services/doc-generator services/egress-proxy`.

!!! note "Windows"
    A few tests start shell scripts (for example `packages/sdk-python/tests/test_smoke_scripts.py`)
    and need Git Bash first on `PATH`. A failure there on Windows without it is not your change.

### Node.js (gateway-api)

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

## 5. Run linters

=== "macOS / Linux"
    ```bash
    # Python (ruff + mypy)
    uv run ruff check .
    uv run ruff format --check .
    uv run --with mypy==2.3.0 python tools/mypy-gate/mypy_gate.py --check

    # Node.js
    cd services/gateway-api && pnpm lint && pnpm format:check
    ```

=== "Windows (PowerShell)"
    ```powershell
    # Python (ruff + mypy)
    uv run ruff check .
    uv run ruff format --check .
    uv run --with mypy==2.3.0 python tools/mypy-gate/mypy_gate.py --check

    # Node.js
    cd services/gateway-api; pnpm lint; pnpm format:check
    ```

`ruff check .` should print `All checks passed!`. `uv run ruff format .` fixes formatting. The mypy step is a ratchet gate, not a clean-run requirement: it fails only when a
package's error count rises above `tools/mypy-gate/baseline.json`. mypy is pinned to the
`mypy_version` recorded in that baseline. Run `--update` only after a change lowers a
count or the pin moves, and commit `baseline.json` together with the CI pin.

## 6. Optional: start the full Docker Compose stack

For integration work involving multiple services:

=== "macOS / Linux"
    ```bash
    cp infra/compose/.env.example infra/compose/.env
    # Set POSTGRES_PASSWORD, INTERNAL_SERVICE_TOKEN_SECRET and OPENCOMPLAI_API_KEY in infra/compose/.env
    docker compose -f infra/compose/docker-compose.yml up --build -d
    ```

=== "Windows (PowerShell)"
    ```powershell
    Copy-Item infra/compose/.env.example infra/compose/.env
    # Set POSTGRES_PASSWORD, INTERNAL_SERVICE_TOKEN_SECRET and OPENCOMPLAI_API_KEY in infra/compose/.env
    docker compose -f infra/compose/docker-compose.yml up --build -d
    ```

See [Deployment Quickstart](../deployment/quickstart.md) for details.

## Repository layout

```text
opencomplai/
├── packages/
│   ├── core/              # Risk assessment engine — Python, Pydantic v2
│   ├── cli/               # CLI tool — Typer + Rich
│   ├── ai/                # Optional intent-analysis plugin (opencomplai-ai)
│   └── sdk-python/        # Python SDK — wraps core
├── services/
│   ├── gateway-api/       # REST API — Node.js + TypeScript + Fastify
│   ├── risk-engine/       # Risk classification — Python + FastAPI
│   ├── evidence-vault/    # hash-chained ledger + CAS — Python + FastAPI + PostgreSQL
│   ├── doc-generator/     # Annex IV dossier generator — Python + FastAPI
│   └── egress-proxy/      # Allowlisted egress enforcer — Python + FastAPI
├── infra/
│   ├── docker/            # Dockerfiles
│   ├── compose/           # Docker Compose + .env.example
│   └── migrations/        # Alembic migrations
├── docs/                  # MkDocs documentation
├── sync/                  # bootstrap.sh, doctor.py and other helper scripts
├── scripts/               # smoke tests, generators and release helpers
├── tools/                 # mypy gate, ledger verifier, pack tooling
├── tests/                 # shared test fixtures
└── .github/workflows/     # CI (ci-python.yml, ci-node.yml, ci-docker.yml, ...)
```

## Troubleshooting

### `uv` not found

=== "macOS / Linux"
    ```bash
    pip install uv
    # or on macOS:
    brew install uv
    ```

=== "Windows (PowerShell)"
    ```powershell
    pip install uv
    # or:
    winget install astral-sh.uv
    ```

### `pnpm` not found

=== "macOS / Linux"
    ```bash
    npm install -g pnpm
    ```

=== "Windows (PowerShell)"
    ```powershell
    npm install -g pnpm
    ```

### Pre-commit hook fails

=== "macOS / Linux"
    ```bash
    # See exactly what failed
    pre-commit run --all-files

    # Fix and re-commit (do NOT use --no-verify on real commits)
    ```

=== "Windows (PowerShell)"
    ```powershell
    # See exactly what failed
    pre-commit run --all-files

    # Fix and re-commit (do NOT use --no-verify on real commits)
    ```

### Docker Compose services not healthy

=== "macOS / Linux"
    ```bash
    docker compose -f infra/compose/docker-compose.yml logs --tail=50 <service-name>
    ```

=== "Windows (PowerShell)"
    ```powershell
    docker compose -f infra/compose/docker-compose.yml logs --tail=50 <service-name>
    ```

Common causes: `POSTGRES_PASSWORD`, `INTERNAL_SERVICE_TOKEN_SECRET` or `OPENCOMPLAI_API_KEY` not set in `infra/compose/.env`. `docker compose` stops with `... is required` for the first two; a gateway without the third exits at start. See [Deployment Quickstart](../deployment/quickstart.md#clone-and-configure).
