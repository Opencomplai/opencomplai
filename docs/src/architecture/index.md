# Architecture

Opencomplai is a monorepo with two execution modes: local (the CLI and SDK run everything in your process) and service-backed (the CLI calls the gateway API of the Docker Compose stack). Local mode is the default and needs no Docker.

## Components

| Component | Kind | Language | Responsibility |
|---|---|---|---|
| `opencomplai-core` | Python package | Python 3.11, Pydantic v2 | Rule engine — deterministic risk assessment, no HTTP. |
| `opencomplai-cli` | Python package | Python 3.11, Typer, Rich | The `opencomplai` command: `init`, `check`, `gaps`, `recommend`, `scan`, `validate-manifest`, `docs generate` and more. See the [CLI reference](../cli/index.md). |
| `opencomplai-ai` | Python package (optional) | Python 3.11 | Intent analysis plugin behind `scan --ai-intent`; the default matcher needs no model download. |
| `opencomplai` (SDK) | Python package | Python 3.11 | Stable pip-installable surface wrapping `core`, plus `AgentDecisionLog` and `RuntimeReporter`. Depends on `core` and `cli`. See the [SDK reference](../sdk/api-reference.md). |
| `gateway-api` | Service | Node.js 24, TypeScript, Fastify | REST API gateway — request validation, routing to backend services. |
| `risk-engine` | Service | Python, FastAPI | Risk classification as a service. |
| `evidence-vault` | Service | Python, FastAPI, PostgreSQL | Append-only hash-chained ledger + content-addressed evidence storage. |
| `doc-generator` | Service | Python, FastAPI | Annex IV compliance dossier generation. |
| `egress-proxy` | Service | Python, FastAPI | Allowlisted outbound traffic enforcer (REQ-ARC-001). |

## Two execution modes

### Local mode (no Docker required)

```text
Developer machine
│
└── opencomplai check
    │
    ├── Reads system-manifest.json
    ├── Calls opencomplai-core engine (in-process)
    ├── Produces RiskResult
    └── Writes compliance-artifact.json
```

This is the default. No services, no network.

### Service-backed mode (OPENCOMPLAI_API_URL set)

```text
Developer machine / CI runner
│
└── opencomplai check
    │
    └── HTTP gateway-api :8080
                │
        ┌───────┼───────────┐
        ▼       ▼           ▼
    risk-   evidence-  doc-
    engine  vault      generator
    :8001   :8002      :8003
        │       │
        └───────┘
        egress-proxy :8004
        (allowlist enforcement)
```

In service-backed mode the CLI sends no credentials, so it works only against a gateway with authentication switched off; see [Deployment Quickstart](../deployment/quickstart.md#run-a-compliance-check).

## Deployment stack

See [Architecture: System Design](system-design.md) and [Deployment Quickstart](../deployment/quickstart.md).

## Sections

- [System Design](system-design.md) — the local and service-backed scan flows and the network layout.
- [Data Model](data-model.md) — Pydantic models that form the shared data contract.
- [ADR: Local serve vs hosted dashboard](adr-local-serve-vs-saas.md) and [ADR: Proposal leads tier](adr-proposal-leads.md) — recorded decisions.
