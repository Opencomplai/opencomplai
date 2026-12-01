# Authentication Configuration

**Compliance mapping:** ISO 27001 A.8.5 · SOC 2 CC6.1 · NIST PR.AA · FedRAMP IA-2

---

## Two Authentication Modes

| Mode | When to use | Env var |
|---|---|---|
| API-key | Self-hosted, single-operator | `OPENCOMPLAI_API_KEY` |
| OIDC JWT | Multi-user / SaaS | `OIDC_JWKS_URI` |

`OIDC_JWKS_URI` takes priority. When set, `OPENCOMPLAI_API_KEY` is ignored.

The gateway is fail-closed. It exits at startup, with a message in its log, unless one mode is
configured or `OPENCOMPLAI_AUTH_DISABLED=1` is set. `GET /health` is the only endpoint that needs
no credentials.

---

## API-Key Mode (Self-Hosted)

=== "macOS / Linux"
    ```bash
    OPENCOMPLAI_API_KEY=$(python -c "import secrets; print(secrets.token_urlsafe(32))")
    ```

=== "Windows (PowerShell)"
    ```powershell
    $env:OPENCOMPLAI_API_KEY = python -c "import secrets; print(secrets.token_urlsafe(32))"
    ```

Put the key in `infra/compose/.env` as `OPENCOMPLAI_API_KEY` and restart the gateway. All
non-health requests must carry `x-api-key: <key>`:

=== "macOS / Linux"
    ```bash
    curl http://localhost:8080/v1/portfolio -H "x-api-key: $OPENCOMPLAI_API_KEY"
    # {"systems":[],"count":0}
    ```

=== "Windows (PowerShell)"
    ```powershell
    Invoke-RestMethod http://localhost:8080/v1/portfolio -Headers @{ "x-api-key" = $env:OPENCOMPLAI_API_KEY }
    ```

Without the header the gateway answers `401` with `error_code: POLICY_DENIED`. A shared key
authenticates the deployment as a whole, as the tenant named by `OPENCOMPLAI_API_KEY_TENANT_ID`
(default `oss-default`), and every caller appears in the ledger as `api-key-caller`.

---

## OIDC JWT Mode (Multi-User / SaaS)

```bash
# Auth0
OIDC_JWKS_URI=https://your-tenant.auth0.com/.well-known/jwks.json
OIDC_ISSUER=https://your-tenant.auth0.com/
OIDC_AUDIENCE=https://your-api-identifier

# Entra ID
OIDC_JWKS_URI=https://login.microsoftonline.com/<tenant>/discovery/v2.0/keys
OIDC_ISSUER=https://login.microsoftonline.com/<tenant>/v2.0
OIDC_AUDIENCE=<application-id-uri-or-client-id>
```

`OIDC_ISSUER`, `OIDC_AUDIENCE` and `OIDC_TENANT_CLAIM` (the name of the token claim that holds the
tenant id) are all required whenever `OIDC_JWKS_URI` is set — the gateway refuses to start
otherwise. A token without that claim is refused with `401`. The reference compose file passes only
`OIDC_JWKS_URI` to the gateway, so add the other three to the `gateway-api` service's
`environment:` in `infra/compose/docker-compose.yml`. All requests must carry `Authorization: Bearer <jwt>`. The gateway
(`services/gateway-api/src/middleware/auth.ts`, via `jose`) verifies the JWT against the JWKS
endpoint and enforces, on every request: signature (RS256 only — other algorithms, including
`none`, are rejected), `exp`, `nbf` (with a small clock-skew tolerance, `OIDC_CLOCK_TOLERANCE_SEC`,
default 5s), `iss`, and `aud`.

Both auth modes sit behind a global rate limit (`OPENCOMPLAI_RATE_LIMIT_MAX` /
`OPENCOMPLAI_RATE_LIMIT_WINDOW_MS`, default 300 requests / 60s per client) plus a stricter budget
counted only against auth failures (`OPENCOMPLAI_AUTH_FAILURE_RATE_LIMIT_MAX` /
`OPENCOMPLAI_AUTH_FAILURE_RATE_LIMIT_WINDOW_MS`, default 10 / 60s), to slow down credential
stuffing and token-guessing.

---

## MFA Enforcement

Enforce MFA for admin-role users at the IdP level, not in application code. Configure an MFA policy in your IdP (Auth0 Actions, Entra Conditional Access, Cognito MFA) before connecting to production.

---

## Local Development Only

```bash
OPENCOMPLAI_AUTH_DISABLED=1   # NEVER in production
```

Set it in `infra/compose/.env` with `OPENCOMPLAI_API_KEY` left empty. The gateway logs a warning at
every start. In this mode the `actor_id` in a human-override request is taken from the request
body, because there is no authenticated caller to take it from. The `opencomplai` CLI sends no
credentials, so its service mode (`OPENCOMPLAI_API_URL`) works only against a gateway started this
way; see [Deployment Quickstart](quickstart.md#run-a-compliance-check).
