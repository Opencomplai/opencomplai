# OpenComplAI: Compliance-as-Code for AI Pipelines

**Stop manual audits → Start shipping.**

OpenComplAI brings AI compliance directly into your CI/CD pipeline, turning fragmented legal mandates into automated, machine-readable "Pre-Ship Checks." The EU AI Act is evaluated natively (a few rows still await external review of their mapping); NIST AI RMF 1.0 is evaluated from the same evidence, mapping pending external review.

[![CI (Python)](https://github.com/Opencomplai/opencomplai/actions/workflows/ci-python.yml/badge.svg?branch=main)](https://github.com/Opencomplai/opencomplai/actions/workflows/ci-python.yml) [![CI (Node)](https://github.com/Opencomplai/opencomplai/actions/workflows/ci-node.yml/badge.svg?branch=main)](https://github.com/Opencomplai/opencomplai/actions/workflows/ci-node.yml) [![PyPI](https://img.shields.io/pypi/v/opencomplai)](https://pypi.org/project/opencomplai/) [![GitHub Marketplace](https://img.shields.io/badge/Marketplace-OpenComplAI%20check-blue?logo=github)](https://github.com/marketplace/actions/opencomplai-check) [![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](LICENSE) [![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/) [![Node.js 24+](https://img.shields.io/badge/node-24%2B-339933)](https://nodejs.org/) [![OpenSSF Scorecard](https://api.securityscorecards.dev/projects/github.com/Opencomplai/opencomplai/badge)](https://securityscorecards.dev/viewer/?uri=github.com/Opencomplai/opencomplai) [![Good first issues](https://img.shields.io/github/issues/Opencomplai/opencomplai/good%20first%20issue?label=good%20first%20issues)](https://github.com/Opencomplai/opencomplai/labels/good%20first%20issue) [![Contributors](https://img.shields.io/github/contributors/Opencomplai/opencomplai)](https://github.com/Opencomplai/opencomplai/graphs/contributors)

**Not sure whether the EU AI Act applies to your AI system?** [Try the free EU AI Act checker](https://opencomplai.com/resources/eu-ai-act-checker?utm_source=github&utm_medium=readme&utm_campaign=checker-launch): rules-based, a few minutes, not legal advice.

## Quick Start

Get your first compliance check running in **under 15 minutes**:

```bash
pip install opencomplai
```

This installs the CLI, core rule engine, and SDK with a stable API contract (see
[CHANGELOG](CHANGELOG.md) for exit-code and artifact-schema guarantees). Prefer an
isolated install? `uv tool install opencomplai` or `pipx install opencomplai` work too.

```bash
opencomplai init --system-id my-model --intended-purpose "customer support chatbot"
opencomplai check --scan --with-gaps
opencomplai gaps
```

If your system may be high-risk, run the [applicability checker](docs/src/getting-started/quick-start.md#say-who-you-are-the-applicability-checker) first (`opencomplai checker --write-manifest system-manifest.json`), because `check` alone classifies only by the words in `intended_purpose`.

`check --scan --with-gaps` reads your code and records each EU AI Act obligation; `gaps` prints them as Met, Partial, Missing or Unverified. Run `opencomplai recommend` for next steps, and see [Reading your result](docs/src/getting-started/quick-start.md#reading-your-result).

`opencomplai scan --quick` needs no setup at all.

That's the local loop. For the full path — CI gate, optional dashboard push, pre-commit
hook, and self-hosted Docker Compose — see the
[Deployment Journey](docs/src/getting-started/deployment-journey.md).

## Why OpenComplAI?

Traditional GRC tools are disconnected dashboards that create "velocity tax." We shift compliance left:

- **Prevent Non-Compliance:** Gate releases by blocking builds that violate safety rules.
- **Automated Evidence:** `opencomplai check` writes `compliance-artifact.json` with evidence hashes for every run; it is signed only when you pass `--sign` and a local signing key exists.
- **Frameworks Side by Side:** Assess one system against the EU AI Act and NIST AI RMF 1.0 side by side (`opencomplai gaps --target EU_AI_ACT --target NIST_AI_RMF`). The EU AI Act is evaluated natively; NIST AI RMF is re-projected from that same evidence; ISO/IEC 42001 and ISO/IEC 27090 are checked from evidence where the scan or a repository document supports it and read Unverified until you record an attestation, and further packs are evaluated or in beta. Every mapping is pending external review. The status of each framework is in [Frameworks](docs/src/frameworks/index.md) and [below](#frameworks).

**Get involved:** [Roadmap](ROADMAP.md) · [Contributing](CONTRIBUTING.md) · [Discussions](https://github.com/Opencomplai/opencomplai/discussions)

## Demo

![OpenComplAI quickstart — opencomplai scan --quick in action](assets/opencomplai-quickstart.gif)

![OpenComplAI in 22 seconds: install, check, and the pass, fail and block exit codes](assets/opencomplai-launch.gif)

<video src="assets/opencomplai.mp4" controls width="100%">
  Your browser does not support the video tag.
</video>

[Watch the full narrated walkthrough (MP4)](assets/opencomplai.mp4) — the first GIF above is the
30-second zero-setup scan; the MP4 is the deeper narrated tour.

## Who it is for

Teams that build, fine-tune or substantially modify AI systems and need a per-release EU AI Act check in CI.
It is not a GRC platform or an eval tool; it runs beside them and stays offline unless you run `opencomplai push` or opt in to fetching an attestation bundle.
See [Works alongside other tools](docs/src/guides/works-alongside.md).

## How It Works (The 3-Minute Setup)

1. **Define:** Create a compliance manifest for your model.
2. **Integrate:** Copy the ready-made [GitHub Actions/GitLab CI workflow](docs/src/guides/ci-integration.md) into your pipeline, or use the [GitHub Action](https://github.com/marketplace/actions/opencomplai-check) for a sticky pull request comment.
3. **Ship:** Get an automated "Pass/Fail" result before your code ever hits production.

[**Check out our Dummy Repo (Sandbox)**](examples/gate-demo/) – *Five fictional systems, one per gate outcome (exit codes 3, 4, 1, 1, 0). Illustrative sandbox, not legal advice. It does not scan code.*

## Core Components

- `opencomplai-core`: The rule engine that evaluates controls.
- `opencomplai-cli`: Run checks locally in your dev environment.
- `opencomplai`: The Python SDK for embedding compliance into your own tooling — and the
  package `pip install opencomplai` actually installs. It depends on `opencomplai-core` and
  `opencomplai-cli`, so a single `pip install opencomplai` pulls in the whole stack (rule
  engine, CLI, and SDK) in one go.

## Scan configuration

`opencomplai scan` inventories files via a repo-root `.ocignore` (not `.gitignore`),
bootstrapped once from `.gitignore` on first scan unless you pass
`--no-ocignore-bootstrap`. `opencomplai check --scan` bootstraps and uses it the same
way; plain `opencomplai check` never touches it. See
[`.ocignore` scan configuration](https://docs.opencomplai.com/getting-started/scanner/#ocignore).

## Frameworks

Assess one system against the EU AI Act and NIST AI RMF 1.0 side by side (`compliance_targets` in the manifest, or `opencomplai gaps --target EU_AI_ACT --target NIST_AI_RMF`). The EU AI Act is evaluated natively; NIST AI RMF is re-projected per subcategory from that same EU AI Act evidence, has a native check on thirteen subcategories, and takes attestations where that evidence is silent (see [NIST AI RMF](docs/src/concepts/nist-ai-rmf.md)). ISO/IEC 42001 and ISO/IEC 27090 (AI security guidance) are evaluated packs, mapping pending external review: a row is checked from evidence where the scan or a repository document supports it, and reads Unverified until you record an attestation under `framework_inputs` where it does not (`--target ISO_IEC_42001`, `--target ISO_IEC_27090`); see [Framework mappings](docs/src/frameworks/mappings.md) for how the three relate. Eleven more native packs are evaluated the same way, mapping pending external review: ISO/IEC 27001, SOC 2, NIS2, DORA, EBA, EIOPA, GDPR, the Cyber Resilience Act, ETSI EN 304 223, ISO/IEC 42005 and ISO/IEC 23894 (see [More framework packs](docs/src/frameworks/more-packs.md)); `gaps --map-to DORA|EBA` still adds a low-confidence citation per EU AI Act article (see [Mapped regimes](docs/src/concepts/mapped-regimes.md)). Standing line: 24 frameworks by status, evaluated, mapping pending external review: EU AI Act (5 rows: mapping not yet reviewed), NIST AI RMF 1.0 (34 rows: mapping not yet reviewed), ISO/IEC 42001:2023 AI management system (21 rows: mapping not yet reviewed), ISO/IEC 27090:2026 AI security guidance (15 rows: mapping not yet reviewed), ISO/IEC 27001:2022 information security management (118 rows: mapping not yet reviewed), SOC 2 Trust Services Criteria (not a SOC 2 report) (61 rows: mapping not yet reviewed), NIS2 Directive (EU) 2022/2555 cybersecurity measures (21 rows: mapping not yet reviewed), DORA Regulation (EU) 2022/2554 digital operational resilience (37 rows: mapping not yet reviewed), EBA Guidelines on ICT, outsourcing and loan origination (25 rows: mapping not yet reviewed), EIOPA Opinion on AI governance and risk management (8 rows: mapping not yet reviewed), GDPR Regulation (EU) 2016/679, duties relevant to AI systems (21 rows: mapping not yet reviewed), Cyber Resilience Act Regulation (EU) 2024/2847 (63 rows: mapping not yet reviewed), ETSI EN 304 223 baseline cyber security for AI (72 rows: mapping not yet reviewed), ISO/IEC 42005:2025 AI system impact assessment (20 rows: mapping not yet reviewed), ISO/IEC 23894:2023 AI risk management guidance (23 rows: mapping not yet reviewed); beta: UK agentic AI controls (FCA-aligned) (8 rows: mapping not yet reviewed), OWASP Top 10 for LLM Applications (2025) (10 rows: mapping not yet reviewed), OWASP Top 10 for Agentic Applications (2026) (10 rows: mapping not yet reviewed), Colorado ADMT Act (SB 26-189, C.R.S. 6-1-1701 to 6-1-1709) (10 rows: mapping not yet reviewed), NYC Local Law 144 of 2021, automated employment decision tools (8 rows: mapping not yet reviewed), California CCPA regulations on ADMT and risk assessments (CPPA) (9 rows: mapping not yet reviewed), ISO/IEC 27701:2025 privacy information management, controls relevant to AI systems (44 rows: mapping not yet reviewed), California CCPA as amended by the CPRA, business duties relevant to AI systems (22 rows: mapping not yet reviewed), UK FCA AI control library, twelve control domains (20 rows: mapping not yet reviewed). See [Frameworks](docs/src/frameworks/index.md).

## Community & Feedback

OpenComplAI is free to use today — `opencomplai scan --quick` and the EU AI Act Checker below
both work with zero setup. We're actively building with early adopters and want your feedback.

- **[Join our Developer Discord](https://discord.gg/egjX5JgQJ)** — discuss EU AI Act workflows, pipeline integration, and stress-test the engine with other MLOps engineers
- [Report a bug](https://github.com/Opencomplai/opencomplai/issues/new?template=bug-report.yml) · [Request a feature](https://github.com/Opencomplai/opencomplai/discussions/new?category=ideas)
- [LinkedIn](https://www.linkedin.com/company/opencomplai) · [Reddit research community](https://www.reddit.com/user/akin_opencomplai/m/opencomplai_research/)

## EU AI Act Checker

Not sure whether the EU AI Act applies to your system, or which obligations you carry as a provider versus a deployer? Use the interactive [EU AI Act Checker](https://docs.opencomplai.com/getting-started/eu-ai-act-checker/) — a browser-based wizard covering scope, high-risk classification, GPAI, and obligations. No account needed. Or run it locally:

```bash
opencomplai checker --web          # opens the hosted docs page
opencomplai checker --web --local  # serves a self-contained copy offline
```

## Persistent control register & honest Annex IV documentation

Beyond the per-run pass/fail gate, Opencomplai maintains a **persistent
control register** (requires an evidence vault): one control per EU AI Act
article, tracked across runs with an owner, an evidence-freshness TTL, and a
state (`satisfied` / `evidence_missing` / `evidence_stale` / `pending_review`
/ `waived`). `opencomplai controls status` gives you a CI-consumable summary
of exactly what's missing or gone stale.

The Annex IV dossier generated by `opencomplai docs generate` never claims
more than the code actually does: every field is either automated from your
manifest and risk classification, wired evidence loaded from a real scan/eval
report, or an explicit provider-attestation placeholder when nobody has
supplied it yet. Opencomplai assembles supporting evidence — **it does not
certify that you are compliant**. For a HIGH-risk system,
`opencomplai docs generate` is the release gate for the dossier: it exits 2
(`VALIDATION_FAIL`), and the doc-generator service returns 422, while the
dossier still carries placeholders, unless `--allow-incomplete` is passed.
`opencomplai check` does not validate the dossier, so a CI job gates on this
only if it runs `docs generate` (see
[docs generate](docs/src/cli/docs-generate.md)). See
[Controls Lifecycle](docs/src/concepts/controls.md) and the
[Annex IV Coverage Ledger](docs/src/concepts/annex-iv-coverage.md) for the
full breakdown.

## Architecture overview

| Component | Kind | Responsibility |
|---|---|---|
| core | package | Risk assessment primitives and policy mapping logic (no HTTP). |
| cli | package | Command-line interface that runs local checks and orchestrates workflows. |
| sdk-python | package | Python SDK that wraps the core and provides a stable integration surface. |
| gateway-api | service | HTTP entrypoint for multi-service deployments; request validation and routing. |
| risk-engine | service | Risk classification execution and rules evaluation as a service. |
| evidence-vault | service | Evidence storage with immutability guarantees and content-addressed artifacts. |
| doc-generator | service | Dossier/document generation (e.g. Annex IV-style outputs) from stored evidence. |
| egress-proxy | service | Allowlisted egress enforcement for controlled external connectivity. |

## Repository layout

```text
opencomplai/
├── packages/
│   ├── core/              # Risk assessment engine — Python, Pydantic v2, no HTTP
│   ├── cli/               # CLI tool — Typer + Rich, calls core or gateway-api
│   └── sdk-python/        # Python SDK — pip-installable, wraps core
├── services/
│   ├── gateway-api/       # REST API — Node.js + TypeScript + Fastify (OpenAPI-first)
│   ├── risk-engine/       # Risk classification service — Python + FastAPI
│   ├── evidence-vault/    # Tamper-evident, hash-chained ledger + CAS — Python + FastAPI + PostgreSQL
│   ├── doc-generator/     # Annex IV dossier generator — Python + FastAPI
│   └── egress-proxy/      # Allowlisted egress enforcer — Python + FastAPI
├── tools/
│   └── verify-ledger/     # Evidence ledger chain verification tool
├── infra/
│   ├── docker/            # Dockerfiles (one per service)
│   ├── compose/           # Docker Compose reference deployment + .env.example
│   └── migrations/        # Alembic database migrations
├── docs/                  # MkDocs documentation (published via GitHub Actions)
├── examples/              # Working code examples
├── sync/                  # bootstrap.sh, doctor.py, verify-sbom.sh, demo seed/reset scripts
├── scripts/               # generate_principle_docs.py
└── .github/
    ├── workflows/         # GitHub Actions CI workflows
    ├── ISSUE_TEMPLATE/
    └── pull_request_template.md
```

## Editions

Opencomplai is open-core:

- **Community Edition** — this repository, licensed under **AGPL-3.0**. The full risk
  assessment engine, CLI, SDK, services, and EU AI Act checker.
- **Enterprise Edition** — a hosted premium dashboard and commercial support, available under a commercial licence. See
  [opencomplai.com](https://opencomplai.com) for details.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup, workflow conventions, and code
style. Look for issues labelled `good first issue` to find starter-sized contributions. All
contributors sign the [Contributor Licence Agreement](CLA.md).

## Maintainers

OpenComplAI is currently maintained by [@OpenComplaiCTO](https://github.com/OpenComplaiCTO).
Pull requests are typically reviewed within a few business days — if you haven't heard back
after a week, ping the PR directly or ask in
[GitHub Discussions](https://github.com/Opencomplai/opencomplai/discussions).

## AI use

The core rule engine (`packages/core`) and CLI are fully deterministic and rule-based — no
LLM or ML inference. An optional `packages/ai` plugin adds intent classification (a
deterministic code-signal matcher, plus an optional `[deep]` extra for local GGUF LLMs via
llama-cpp-python, which are the only local model inference); it is not installed or used
unless a maintainer or contributor explicitly opts in.

`pyproject.toml`, `package.json`, and `requirements*.txt` files are scanned in CI for
unapproved AI/LLM packages (excluding `tests/`, `examples/`, `fixtures/`, `node_modules/`,
`.venv/`, and `dist/` paths). See
[docs/security/ai-inventory.md](docs/security/ai-inventory.md) for the full inventory and
the process for approving future AI dependencies.

## Licence

Copyright (C) OpencomplAI Ltd, a company registered in England and Wales (company number
17546179), the licensor of Opencomplai. Opencomplai Community Edition is licensed under the
GNU Affero General Public Licence v3.0 (AGPL-3.0) — see [LICENSE](LICENSE) and
[NOTICE](NOTICE). For use cases that the AGPL does not fit, a commercial
licence is available as part of the Enterprise Edition; contact us via
[opencomplai.com](https://opencomplai.com).
