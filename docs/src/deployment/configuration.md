# Configuration

Runtime configuration for the Docker Compose stack is set in `infra/compose/.env` (copied from `infra/compose/.env.example`).

!!! note "How a variable reaches a container"
    Compose reads `.env` only to fill in the `${VAR}` references in `docker-compose.yml`. A
    variable reaches a container only if the compose file lists it under that service's
    `environment:`. The tables below mark a variable **compose edit** when it works only after you
    add it to the service's `environment:` in `infra/compose/docker-compose.yml` (or in an override
    file). Setting it in `.env` alone changes nothing.

## Environment variable reference

### PostgreSQL (required)

| Variable | Default | Description |
|---|---|---|
| `POSTGRES_DB` | `opencomplai` | Database name. |
| `POSTGRES_USER` | `opencomplai` | Database user. |
| `POSTGRES_PASSWORD` | *(none — required)* | Database password. **The stack will not start without this.** |

### Gateway API

| Variable | Default | Description |
|---|---|---|
| `GATEWAY_PORT` | `8080` | Host port for the gateway API. Change if 8080 is in use. |
| `PROXY_TIMEOUT_MS` | `30000` | **Compose edit.** How long the gateway waits for an internal service before it answers `503` (`DEPENDENCY_UNAVAILABLE`), in milliseconds. A value that is not a positive number falls back to the default. The gateway also stops waiting when the client closes the connection. |
| `STATUS_CHECK_TIMEOUT_MS`, `STATUS_CACHE_TTL_MS` | `2000`, `5000` | **Compose edit.** Probe timeout and cache time of `GET /v1/status`; see [Observability](observability.md#get-v1status). |
| `OPENCOMPLAI_RATE_LIMIT_MAX` | `1000` in the compose stack (`300` in the gateway itself) | Requests per client per window. |
| `OPENCOMPLAI_RATE_LIMIT_WINDOW_MS` | `60000` | **Compose edit.** Rate-limit window in milliseconds. |
| `LOG_LEVEL` | `INFO` | Log level of the four Python services. See [Observability](observability.md#logs). |

### Gateway authentication

The gateway exits at startup unless one of these is set. See [Authentication](authentication.md).

| Variable | Default | Description |
|---|---|---|
| `OPENCOMPLAI_API_KEY` | *(empty)* | Shared secret. Every request except `GET /health` must send it as `x-api-key`. |
| `OPENCOMPLAI_AUTH_DISABLED` | *(unset)* | `1` starts the gateway with no authentication. Local development only. |
| `OPENCOMPLAI_API_KEY_TENANT_ID` | `oss-default` | **Compose edit.** Tenant the shared key authenticates as. |
| `OIDC_JWKS_URI` | *(empty)* | Switches the gateway to OIDC JWT mode and ignores `OPENCOMPLAI_API_KEY`. |
| `OIDC_ISSUER`, `OIDC_AUDIENCE`, `OIDC_TENANT_CLAIM` | *(none)* | **Compose edit.** All three are required when `OIDC_JWKS_URI` is set, or the gateway refuses to start. The reference compose file does not pass them on, so OIDC mode needs these added to `gateway-api` `environment:`. |
| `OPENCOMPLAI_AUTH_FAILURE_RATE_LIMIT_MAX`, `OPENCOMPLAI_AUTH_FAILURE_RATE_LIMIT_WINDOW_MS` | `10`, `60000` | **Compose edit.** Budget for failed authentication attempts. |

### Internal service auth (required)

| Variable | Default | Description |
|---|---|---|
| `INTERNAL_SERVICE_TOKEN_SECRET` | *(none — required)* | Shared secret for internal service-to-service authentication between evidence-vault, risk-engine, doc-generator, egress-proxy, and gateway-api. **The stack will not start without this** — docker compose fails closed via `${INTERNAL_SERVICE_TOKEN_SECRET:?...}` before any service starts. Generate with `python -c "import secrets; print(secrets.token_urlsafe(32))"`. |

### Egress proxy

| Variable | Default | Description |
|---|---|---|
| `EGRESS_ALLOWED_DESTINATIONS` | *(empty)* | Comma-separated list of allowed outbound destinations for metadata sync. Leave empty for fully air-gapped mode. Example: `https://dashboard.opencomplai.org` |

### Evidence vault

| Variable | Default | Description |
|---|---|---|
| `EVIDENCE_VAULT_SKIP_MIGRATIONS` | `0` | `1` skips the `alembic upgrade head` the container runs at boot. See [Deployment Quickstart](quickstart.md#database-migrations). |
| `OSS_BADGE_PUBLIC_KEY_PATH` | *(empty)* | Public key the vault checks badge signatures against. When set, `POST /v1/pro/badges/issue` requires a valid `signature`. |

### Signing

These are read by the `opencomplai` CLI on the machine that runs `check`, not by the stack.

| Variable | Default | Description |
|---|---|---|
| `SIGNING_KEY_PRIVATE` | *(unset)* | Base64-encoded PEM of the Ed25519 private key. Takes precedence over the key file; used by `check --sign`, `halt approve` and the CI connectors. |
| *(key file)* `~/.opencomplai/signing.key` | created by `opencomplai init` | Default Ed25519 key for signing status artifacts when `SIGNING_KEY_PRIVATE` is not set. |
| `LOCAL_SIGNING_KEY_PATH` | *(unset)* | Not used for artifact signing (see the two rows above). It no longer signs dossiers (they were HMAC-signed before, which no third party could verify); dossiers use `DOSSIER_SIGNING_KEY_PATH` or `SIGNING_KEY_PRIVATE` and are otherwise unsigned. |

Without a key, `opencomplai check --sign` fails with exit 2; `--sign-if-available` writes an unsigned artifact and prints a warning.

### Risk engine — checker email delivery

The EU AI Act checker's "email a copy" feature posts to the risk engine's
`POST /v1/checker/email`. Every other part of the checker runs entirely in the
browser and needs none of this.

`OPENCOMPLAI_SMTP_HOST` is the switch: with it unset the endpoint returns
`503 MAILER_NOT_CONFIGURED` and nothing else in the stack is affected.

| Variable | Default | Description |
|---|---|---|
| `OPENCOMPLAI_SMTP_HOST` | *(unset)* | SMTP server hostname. **Required to enable email delivery** — unset means the feature is off, not broken. |
| `OPENCOMPLAI_SMTP_PORT` | `587` | SMTP port. |
| `OPENCOMPLAI_SMTP_USERNAME` | *(empty)* | SMTP username. When empty, no `LOGIN` is attempted — use for relays that authenticate by IP. |
| `OPENCOMPLAI_SMTP_PASSWORD` | *(empty)* | SMTP password. |
| `OPENCOMPLAI_SMTP_FROM_ADDRESS` | `noreply@opencomplai.com` | Envelope/From address. Set this to a domain you control, or your mail will fail SPF/DKIM. |
| `OPENCOMPLAI_SMTP_USE_TLS` | `true` | STARTTLS. Only set false for a trusted local relay. |
| `OPENCOMPLAI_TRUSTED_PROXY_HOPS` | `0` | Number of reverse proxies in front of the risk engine. The checker's per-IP rate limits read the Nth-from-last `X-Forwarded-For` entry. Default `0` trusts nothing and keys on the socket peer — raising it without an actual proxy in front lets clients spoof their way past the rate limit. |

Configuring SMTP is **not sufficient** to enable the button on the public docs
site. That also requires the browser to be allowed to reach the risk engine —
see [the checker email section](#eu-ai-act-checker-email-on-the-docs-site).

### Observability (Phase 15)

| Variable | Default | Description |
|---|---|---|
| `OBSERVABILITY_BIND_ADDR` | `127.0.0.1` | Host address the Prometheus and Grafana ports are published on. Loopback by default; set `0.0.0.0` (every IPv4 interface; `::` is the IPv6 equivalent) to expose them to other hosts — see [Observability](observability.md#network-exposure) first, Prometheus has no authentication. |
| `PROMETHEUS_HOST_PORT` | `9090` | Host port for the Prometheus UI. |
| `GRAFANA_HOST_PORT` | `3001` | Host port for the Grafana dashboards. |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | *(unset)* | **Compose edit.** OTLP gRPC endpoint for traces from the Python services, for example `http://otel-collector:4317`. The line in `.env.example` has no effect until a service lists it. |
| `OTEL_SERVICE_NAME` | the service's own name | Service name on logs and telemetry. The compose file sets it for `gateway-api` only; the Python services default to `risk-engine`, `evidence-vault`, `doc-generator` and `egress-proxy`. |

## CLI environment variables

The `opencomplai` CLI also reads these environment variables:

| Variable | Description |
|---|---|
| `OPENCOMPLAI_API_URL` | When set, `opencomplai check` routes through the gateway API instead of running locally. Set to the gateway-api URL, e.g. `http://localhost:8080`. The CLI sends no API key, so this works only against a gateway that has authentication switched off; see [Deployment Quickstart](quickstart.md#run-a-compliance-check). |
| `OPENCOMPLAI_OFFLINE` | Fail-closed network kill switch for the AI plugin. When set (`1`/`true`/`yes`/`on`), no code snippet is sent anywhere and no model is downloaded — operations that would need the network raise instead of degrading quietly. Overrides configuration and any recorded consent. A model file already in the cache still loads, which is how an [air-gapped site stages models](airgap.md#ai-plugin-pre-staged-models). |

### AI plugin data egress

The optional `opencomplai-ai` plugin classifies detected AI usage. **Every model
in the catalog except `saas` runs entirely on this machine and sends nothing.**

The `saas` backend posts code snippets to `https://api.opencomplai.com`. It is
gated three ways:

1. **Offline mode.** With `OPENCOMPLAI_OFFLINE` set it never runs, whatever else
   is configured.
2. **One-time consent.** `opencomplai ai configure --model saas` shows what
   would leave the machine and records an explicit opt-in in
   `~/.opencomplai/ai-config.yaml`. Without a current grant the backend sends
   nothing and reports why. Non-interactive runs are refused rather than
   defaulted in either direction.
3. **Redaction.** Snippets are scrubbed for secret- and PII-shaped content
   before transmission. This is a mitigation, **not a guarantee** — pattern
   matching cannot catch a credential that reads like ordinary text. For a
   regulated deployment the real control is `OPENCOMPLAI_OFFLINE=1` or a local
   model.

Model downloads are pinned to an immutable upstream revision and checksum-
verified where the catalog records one — on download **and** on every cache hit,
so a later local modification of a cached model is caught. An unpinned model is
refused outright when stdin is not interactive: unattended is exactly where an
upstream substitution would go unnoticed.

## EU AI Act checker email on the docs site

Enabling "email a copy" on a hosted docs site takes **three** independent
changes. Any one of them alone leaves the feature non-functional, so they are
listed together here:

1. **Give the risk engine an SMTP server** — see
   [Risk engine — checker email delivery](#risk-engine-checker-email-delivery)
   above. Without `OPENCOMPLAI_SMTP_HOST` the endpoint returns
   `503 MAILER_NOT_CONFIGURED`.

2. **Tell the widget where the risk engine is.** Set the origin in
   `docs/src/assets/js/checker-config.js`:

   ```js
   window.OCOC_RISK_ENGINE_URL = "https://api.example.com";
   ```

   While this is empty the widget **hides the email form** rather than showing a
   button that cannot work. The JSON, Markdown, and print exports are
   unaffected and need no backend.

3. **Allow the browser to reach that origin.** Add it to `connect-src` in the
   `Content-Security-Policy` header in `vercel.json`:

   ```
   connect-src 'self' https://api.example.com;
   ```

   Without this the browser blocks the request no matter what step 2 says.

There is no public risk-engine deployment today, so all three are deliberately
left unset and the email form does not render on the published docs.

When the docs are served from `localhost` (e.g. `mkdocs serve`), the widget
falls back to `http://localhost:8001` on the assumption that a developer is
running the stack locally. It does **not** do this on any other host — that
address would be the visitor's own machine.

## Minimum `.env` for a quickstart

```bash
POSTGRES_PASSWORD=use_a_strong_random_password_here
INTERNAL_SERVICE_TOKEN_SECRET=use_a_strong_random_secret_here
OPENCOMPLAI_API_KEY=use_a_strong_random_api_key_here
```

The first two have no default: `docker compose` fails before any service starts if either is
empty. The third is checked by the gateway, which exits at startup without it (or without
`OPENCOMPLAI_AUTH_DISABLED=1` for local development). All other variables have safe defaults.
