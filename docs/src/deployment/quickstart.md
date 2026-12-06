# Deployment Quickstart

Reference Docker deployment for the full Opencomplai platform: the gateway API, four internal
services, PostgreSQL and the monitoring tools.

You do not need this stack to run `opencomplai check`. The CLI runs a full check on its own, with no
Docker and no network. Deploy the stack when you want the REST API, the hash-chained evidence
ledger or the dossier service.

!!! warning
    Never commit your `.env` file. It contains database credentials and service secrets.

## Prerequisites

- Docker 24+
- Docker Compose v2 (`docker compose version` prints a version)
- Git
- 4 GB RAM
- 10 GB free disk

## Clone and configure

=== "macOS / Linux"
    ```bash
    git clone https://github.com/Opencomplai/opencomplai
    cd opencomplai
    cp infra/compose/.env.example infra/compose/.env
    ```

=== "Windows (PowerShell)"
    ```powershell
    git clone https://github.com/Opencomplai/opencomplai
    cd opencomplai
    Copy-Item infra/compose/.env.example infra/compose/.env
    ```

Edit `infra/compose/.env`. Three values matter on a first run:

| Variable | Why |
|---|---|
| `POSTGRES_PASSWORD` | Required. The example file ships a placeholder (`changeme_use_a_strong_password`); replace it. |
| `INTERNAL_SERVICE_TOKEN_SECRET` | Required, no default. It is empty in the example file, and `docker compose` refuses to start with `INTERNAL_SERVICE_TOKEN_SECRET is required` until you set it. |
| `OPENCOMPLAI_API_KEY` | The gateway refuses to start without it. Every request except `GET /health` must send it as `x-api-key`. For a throwaway local run you can set `OPENCOMPLAI_AUTH_DISABLED=1` instead and leave the key empty. Never do that in production. |

Generate a strong value for each secret:

=== "macOS / Linux"
    ```bash
    python3 -c "import secrets; print(secrets.token_urlsafe(32))"
    ```

=== "Windows (PowerShell)"
    ```powershell
    python -c "import secrets; print(secrets.token_urlsafe(32))"
    ```

Run it once per variable and paste each result into `.env`. See [Configuration](configuration.md)
for every variable and [Authentication](authentication.md) for the two auth modes.

## Start the stack

```bash
docker compose -f infra/compose/docker-compose.yml up --build -d
```

The first run builds the service images and can take several minutes. When it returns, Compose has
started: PostgreSQL, Redis, evidence-vault, risk-engine, doc-generator, egress-proxy, gateway-api,
the one-shot demo-seeder, otel-collector, falco, Prometheus and Grafana.

Two of these are optional. `falco` is runtime security monitoring and runs privileged, so it may
not start on every host. To start only the application services and leave monitoring out:

```bash
docker compose -f infra/compose/docker-compose.yml up --build -d \
  postgres evidence-vault risk-engine doc-generator egress-proxy gateway-api
```

## Database migrations

evidence-vault runs its Alembic migrations automatically at container boot,
before it starts serving traffic. The container's entrypoint runs `alembic
upgrade head` against `DATABASE_URL` and refuses to start (non-zero exit,
container stays unhealthy) if that fails, rather than serving requests
against an unmigrated database. `docker compose up` needs no separate
migration step.

To skip this (for example, you run migrations yourself as a separate step), set
`EVIDENCE_VAULT_SKIP_MIGRATIONS=1` in `infra/compose/.env`. To run migrations manually instead, see
[infra/migrations/README.md](https://github.com/Opencomplai/opencomplai/blob/main/infra/migrations/README.md):

```bash
cd services/evidence-vault
DATABASE_URL=postgresql://<user>:<password>@localhost:5432/<db> alembic upgrade head
```

## Verify all services are healthy

=== "macOS / Linux"
    ```bash
    docker compose -f infra/compose/docker-compose.yml ps

    curl http://localhost:8080/health
    # {"status":"ok","service":"gateway-api","version":"0.18.1"}

    curl "http://localhost:8080/v1/status?strict=1" -H "x-api-key: $OPENCOMPLAI_API_KEY"
    # {"status":"ok","service":"gateway-api", ... "services":{"risk-engine":{"status":"ok", ...
    ```

=== "Windows (PowerShell)"
    ```powershell
    docker compose -f infra/compose/docker-compose.yml ps

    Invoke-WebRequest -Uri "http://localhost:8080/health" -UseBasicParsing
    # {"status":"ok","service":"gateway-api","version":"0.18.1"}

    Invoke-RestMethod -Uri "http://localhost:8080/v1/status?strict=1" -Headers @{ "x-api-key" = $env:OPENCOMPLAI_API_KEY }
    # status: ok, with one entry per internal service
    ```

What you should see:

- In `ps`, `postgres`, `redis`, `evidence-vault`, `risk-engine`, `doc-generator`, `egress-proxy`
  and `gateway-api` show `(healthy)`. `demo-seeder` shows `Exited (0)`: it loads sample systems
  once and stops. Prometheus and Grafana define no health check, so they show only `Up`.
- `/health` answers without credentials. `/v1/status?strict=1` needs your key (set
  `OPENCOMPLAI_API_KEY` in your shell to the value in `.env`) and returns `200` with
  `"status": "ok"` when every internal service answers, or `503` when one does not.

If a service stays unhealthy, read its log: `docker compose -f infra/compose/docker-compose.yml logs <service>`.
A gateway that exits straight away is almost always a missing `OPENCOMPLAI_API_KEY`. The log says so.

## Service ports (default)

| Service | Port | Reachable from the host |
|---|---|---|
| gateway-api | 8080 (`GATEWAY_PORT`) | Yes. Main entry point, all interfaces, behind its own authentication. |
| risk-engine | 8001 | No, internal network only. |
| evidence-vault | 8002 | No, internal network only. |
| doc-generator | 8003 | No, internal network only. |
| egress-proxy | 8004 | No, internal network only. |
| prometheus | 9090 | Yes, on `127.0.0.1` only by default. |
| grafana | 3001 | Yes, on `127.0.0.1` only by default. |

## Run a compliance check

The default `opencomplai check` runs the whole check on your machine and needs no stack:

=== "macOS / Linux"
    ```bash
    pip install opencomplai
    opencomplai init --system-id "my-model" --intended-purpose "customer support chatbot"
    opencomplai check --scan --with-gaps
    ```

=== "Windows (PowerShell)"
    ```powershell
    pip install opencomplai
    opencomplai init --system-id "my-model" --intended-purpose "customer support chatbot"
    opencomplai check --scan --with-gaps
    ```

You should see `result: PASS` for this low-risk purpose and `Artifact written to
compliance-artifact.json`. With `--with-gaps` that file carries the per-article rows; print them
with `opencomplai gaps` and see [`gaps`](../cli/gaps.md).

To route the same check through the stack, set `OPENCOMPLAI_API_URL`. The CLI then calls the
gateway for classification, claim verification, dossier generation and ledger events:

=== "macOS / Linux"
    ```bash
    OPENCOMPLAI_API_URL=http://localhost:8080 opencomplai check
    ```

=== "Windows (PowerShell)"
    ```powershell
    $env:OPENCOMPLAI_API_URL = "http://localhost:8080"
    opencomplai check
    ```

!!! warning "Service mode needs a gateway with authentication switched off"
    In 0.17.0 and 0.18.0 the CLI does not send an API key or a token to the gateway. Against a gateway that
    requires `x-api-key` the check ends with `result: VALIDATION_FAIL`, `failed_controls:
    MANIFEST_INVALID` and exit `2`, because the gateway answered `401` to the manifest call. To use
    service mode, start the gateway with `OPENCOMPLAI_AUTH_DISABLED=1` (local development only),
    or run the check locally and call the [REST API](../api/rest-api.md) with your key for the
    stack features you need.

## Stop the stack

```bash
docker compose -f infra/compose/docker-compose.yml down
# To also remove volumes (deletes all evidence data):
docker compose -f infra/compose/docker-compose.yml down -v
```

## Air-gap mode

Set `EGRESS_ALLOWED_DESTINATIONS=` (empty) in `infra/compose/.env` to disable all outbound traffic. All compliance checks run fully locally. See [Air-gap](airgap.md).
