# Observability Setup

**Compliance mapping:** ISO 27001 A.8.16 · SOC 2 CC7.2 · NIST DE.CM · FedRAMP AU-6/SI-4

---

## Overview

The Docker Compose stack bundles a monitoring pipeline. Every service exposes Prometheus metrics, and Prometheus scrapes them directly:

| Component | Role |
|---|---|
| `prometheus` | Scrapes `/metrics` from `risk-engine`, `evidence-vault`, `doc-generator` and `egress-proxy`, and `gateway-api` on port 9464. |
| `grafana` | Reads from Prometheus and hosts the provisioned `Opencomplai — Compliance Health` dashboard. |
| `otel-collector` | Receives OTLP on ports 4317 and 4318. It writes traces to its own log and exposes metrics on port 8889, which Prometheus does not scrape. Nothing sends it data until you point a service at it (see [Environment Variables](#environment-variables)). |
| `falco` | Runtime security monitoring of the containers (privileged). |

---

## Logs

The Python services write logs to standard output as one JSON object per line. Each line carries `ts`, `level`, `logger`, `service`, `msg` and, for logged exceptions, `exc_info`. `trace_id` appears only when an OpenTelemetry span is active, for example with external OpenTelemetry instrumentation, so you can match a log line to its trace. `OTEL_SERVICE_NAME` sets the `service` field. uvicorn's own startup and access lines keep its plain-text format.

### Configuration

| Variable | Default | Description |
|---|---|---|
| `LOG_LEVEL` | `INFO` | Log level name (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`, case-insensitive) or number. An unrecognised value falls back to `INFO` and logs a warning. |

---

## Quick Start

1. Create `infra/compose/.env` and set the required secrets, as in the
   [Deployment Quickstart](quickstart.md#clone-and-configure).

2. Start the stack:

   ```bash
   docker compose -f infra/compose/docker-compose.yml up --build -d
   ```

3. Open Grafana at `http://localhost:3001`. Anonymous Viewer access is on, so no login is
   needed to see the dashboards. Grafana and Prometheus listen on this machine's loopback
   only by default; see [Network exposure](#network-exposure).

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `OTEL_EXPORTER_OTLP_ENDPOINT` | *(unset)* | gRPC OTLP endpoint the Python services send traces to, for example `http://otel-collector:4317`. Only effective once it is added to a service's `environment:` in `docker-compose.yml` (see below). |
| `OTEL_SERVICE_NAME` | the service's own name | Service name on logs and telemetry. The compose file sets it for `gateway-api` only; the others default to `risk-engine`, `evidence-vault`, `doc-generator` and `egress-proxy`. |
| `OBSERVABILITY_BIND_ADDR` | `127.0.0.1` | Host address the Prometheus and Grafana ports are published on. Loopback by default; `0.0.0.0` publishes on every IPv4 interface and `::` is the IPv6 equivalent (see [Network exposure](#network-exposure)) |
| `PROMETHEUS_HOST_PORT` | `9090` | Host port for Prometheus UI |
| `GRAFANA_HOST_PORT` | `3001` | Host port for Grafana UI |

`infra/compose/.env.example` contains an `OTEL_EXPORTER_OTLP_ENDPOINT` line, but Compose uses `.env` only to fill in `${VAR}` references, and `docker-compose.yml` does not pass this variable to any service. Setting it in `.env` therefore changes nothing. To export traces, add it under the `environment:` of each Python service you want traced, then recreate the containers:

```yaml
    environment:
      OTEL_EXPORTER_OTLP_ENDPOINT: http://otel-collector:4317
```

The collector writes the traces it receives to its own log (`docker compose logs otel-collector`). Prometheus metrics do not depend on any of this: they are always exposed at each service's `/metrics` endpoint.

### Network exposure

Prometheus and Grafana are operator tools, not part of the API surface, so their host
ports are published on `127.0.0.1` unless you say otherwise. From the Docker host
`http://localhost:3001` and `http://localhost:9090` work as usual; other machines cannot
reach them (see the Docker Engine note below). The gateway (`GATEWAY_PORT`) is unaffected:
it is the stack's entry point and stays published on all interfaces behind its own
authentication.

To reach them from other hosts, set `OBSERVABILITY_BIND_ADDR=0.0.0.0` in `infra/compose/.env`
(every IPv4 interface; `::` is the IPv6 equivalent) or the address of a single interface,
and recreate the containers. The setting covers both ports.

!!! note "Docker Engine on Linux"
    Docker Engine releases before 28.0 may let other hosts on the same network segment
    reach ports published on `127.0.0.1`; 28.0 added a filter for this. If you run an
    older engine on Linux, also block the Prometheus and Grafana ports with a host
    firewall.

!!! warning "Before you expose Grafana or Prometheus"
    - Grafana runs with **anonymous Viewer access enabled**, and its admin login is the stock
      `admin` / `admin`. Change the admin password (sign in, then profile → change
      password) before binding it to anything other than loopback.
    - Prometheus has **no authentication at all**. If other hosts need it, restrict access with
      a firewall or put it behind an authenticating reverse proxy.

---

## Metrics

Each service counts a few events and exposes them at `/metrics`. A counter appears in the output
once it exists, and some only after their first event.

| Metric | Service | Labels | Counts |
|---|---|---|---|
| `opencomplai_trap_detected_total` | risk-engine | `system_id` | Substantial-modification traps found by `POST /v1/risk/classify`. |
| `opencomplai_override_submitted_total` | risk-engine | `decision` | Human overrides accepted. |
| `opencomplai_hitl_audit_failures_total` | risk-engine | none | Human-review actions refused because the ledger write failed. |
| `opencomplai_evals_failed_total` | risk-engine | `category` | Pipeline evaluators that failed. |
| `opencomplai_compliance_check_completed_total` | evidence-vault | `status`, `system_id` | Status artifacts recorded with `POST /v1/pro/ingest/status-artifact`. |
| `opencomplai_first_scan_completed_total` | evidence-vault | `system_id` | First scans recorded for a system. |
| `opencomplai_badge_issued_total` | evidence-vault | `system_id` | Badges issued. |
| `opencomplai_dossier_indexed_total` | evidence-vault | `system_id` | Dossiers added to the index. |
| `opencomplai_dossier_generated_total` | doc-generator | `system_id` | Annex IV dossiers generated. |
| `opencomplai_egress_blocked_total` | egress-proxy | `destination` | Outbound requests refused by the allowlist. |

The canonical ledger event names, such as `compliance_check_started` and `trap_detected`, are
events in the evidence ledger, not metrics; read them with the
[evidence endpoints](../api/rest-api.md#post-v1evidenceevents).

---

## Grafana Dashboard Panels

The provisioned `Opencomplai — Compliance Health` dashboard includes:

- **Control pass rate** — share of recorded status artifacts whose `status` is `pass`
- **Trap detection frequency** — rate of `opencomplai_trap_detected_total` by system
- **Override rate** — rate of `opencomplai_override_submitted_total`
- **Egress blocked events** and **EGRESS_BLOCKED count** — total `opencomplai_egress_blocked_total`
- **BREAK_GLASS_ACTIVATED count** — total `opencomplai_override_submitted_total`
- **First scans completed**, **Dossiers generated** and **Badges issued** — totals of the matching counters
- **Audit Events Rate** — rate of `opencomplai_compliance_check_completed_total`

Two panels read series that no service exports in this release and stay empty (`No data`):
**Time to first scan — P95 (ms)** and **Auth Failure Rate**. Do not build an alert on them.

---

## Health Endpoints

Three distinct endpoints answer three different questions. Pointing a monitor at
the wrong one is the most common way to get misleading signals here.

| Endpoint | Auth | Answers | Use for |
|---|---|---|---|
| `GET /health` (gateway-api) | none | Is the gateway process alive? Contacts nothing. | Kubernetes liveness/readiness, load-balancer checks |
| `GET /v1/status` | required | Is the *system* healthy? Probes every downstream. | Status pages, dashboards, human diagnosis |
| `GET /metrics` (each service) | none | Prometheus time series | Scraping |

### `GET /v1/status`

Probes `risk-engine`, `evidence-vault`, `doc-generator`, and `egress-proxy`
concurrently and reports each one. Results are cached briefly
(`STATUS_CACHE_TTL_MS`, default 5000) so polling does not fan out to the
backend on every request.

```json
{
  "status": "degraded",
  "service": "gateway-api",
  "version": "0.20.0",
  "checked_at": "2026-07-30T20:35:00Z",
  "services": {
    "risk-engine":    { "status": "ok", "latency_ms": 12 },
    "evidence-vault": { "status": "ok", "latency_ms": 9 },
    "doc-generator":  { "status": "unreachable", "latency_ms": 2000, "reason": "timeout" },
    "egress-proxy":   { "status": "ok", "latency_ms": 7 }
  }
}
```

Per-service `status` is one of `ok`, `degraded` (answered, but reported itself
unhealthy), or `unreachable` (no answer). `reason` is one of `timeout`,
`connection_error`, or `http_error`. A service entry carries a `version` only
when that service's health response includes one; the four internal services'
health responses currently do not, so none appears above.

**Monitor this URL, with the `strict` flag:**

```
GET /v1/status?strict=1
```

By default `/v1/status` returns **200 even when degraded** — the request
succeeded and the body is an accurate answer, and many clients discard the body
of a non-2xx response, which would throw away the per-service detail exactly
when it matters. `?strict=1` returns **503 whenever anything is not `ok`**, so a
monitor that only inspects the status code still sees the problem. The body is
identical either way.

The failure mode of the default is silent green: a monitor configured *without*
`?strict=1` reports healthy while the system is degraded. Use the strict URL for
automated monitoring and the plain URL for dashboards that render the detail.

!!! warning "Do not use `/v1/status` as a liveness probe"
    It reflects downstream state, so a single dead backend would restart a
    perfectly healthy gateway. Liveness is `GET /health`, which contacts nothing.

| Variable | Default | Description |
|---|---|---|
| `STATUS_CHECK_TIMEOUT_MS` | `2000` | Per-downstream probe timeout. Probes run concurrently, so this bounds the whole request. |
| `STATUS_CACHE_TTL_MS` | `5000` | How long an aggregate result is reused before re-probing. |

---

## Alert Routing

For production deployments, configure alert routing in Grafana or your SIEM:

| Alert | Threshold | Response |
|---|---|---|
| `opencomplai_egress_blocked_total` rises by 10 or more in 5 min | High | Investigate potential exfiltration |
| `opencomplai_override_submitted_total` rises by 1 or more | Critical | Verify HITL approval exists |
| Gateway answers `401` or `429` more than 5 times a minute | High | Potential brute-force — review source IP. Count them in the gateway log or at your load balancer; no metric exists for this. |
| `GET /v1/status?strict=1` returns `503` | Medium | Service degradation — check service health |

---

## Air-Gapped Deployments

In air-gapped environments where OTel export is not possible:

1. Leave `OTEL_EXPORTER_OTLP_ENDPOINT` unset, which is the default.
2. Prometheus still scrapes each service's `/metrics` endpoint directly.
3. No traces leave the service.

See [Air-Gap Deployment](airgap.md) for full configuration.
