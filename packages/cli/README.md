# opencomplai-cli

[![License: AGPL-3.0](https://img.shields.io/badge/license-AGPL--3.0-blue.svg)](https://www.gnu.org/licenses/agpl-3.0)
[![PyPI](https://img.shields.io/pypi/v/opencomplai-cli.svg)](https://pypi.org/project/opencomplai-cli/)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)

The `opencomplai` command-line tool for AI compliance assessment. It scans your
repository, classifies your AI system against the EU AI Act, reports gaps for every
framework your manifest targets (NIST AI RMF 1.0 is evaluated from the EU AI Act evidence, mapping pending external review),
and produces an auditable, CI-gateable compliance artifact. 24 frameworks by status, evaluated, mapping pending external review: EU AI Act (5 rows: mapping not yet reviewed), NIST AI RMF 1.0 (34 rows: mapping not yet reviewed), ISO/IEC 42001:2023 AI management system (21 rows: mapping not yet reviewed), ISO/IEC 27090:2026 AI security guidance (15 rows: mapping not yet reviewed), ISO/IEC 27001:2022 information security management (118 rows: mapping not yet reviewed), SOC 2 Trust Services Criteria (not a SOC 2 report) (61 rows: mapping not yet reviewed), NIS2 Directive (EU) 2022/2555 cybersecurity measures (21 rows: mapping not yet reviewed), DORA Regulation (EU) 2022/2554 digital operational resilience (37 rows: mapping not yet reviewed), EBA Guidelines on ICT, outsourcing and loan origination (25 rows: mapping not yet reviewed), EIOPA Opinion on AI governance and risk management (8 rows: mapping not yet reviewed), GDPR Regulation (EU) 2016/679, duties relevant to AI systems (21 rows: mapping not yet reviewed), Cyber Resilience Act Regulation (EU) 2024/2847 (63 rows: mapping not yet reviewed), ETSI EN 304 223 baseline cyber security for AI (72 rows: mapping not yet reviewed), ISO/IEC 42005:2025 AI system impact assessment (20 rows: mapping not yet reviewed), ISO/IEC 23894:2023 AI risk management guidance (23 rows: mapping not yet reviewed); beta: UK agentic AI controls (FCA-aligned) (8 rows: mapping not yet reviewed), OWASP Top 10 for LLM Applications (2025) (10 rows: mapping not yet reviewed), OWASP Top 10 for Agentic Applications (2026) (10 rows: mapping not yet reviewed), Colorado ADMT Act (SB 26-189, C.R.S. 6-1-1701 to 6-1-1709) (10 rows: mapping not yet reviewed), NYC Local Law 144 of 2021, automated employment decision tools (8 rows: mapping not yet reviewed), California CCPA regulations on ADMT and risk assessments (CPPA) (9 rows: mapping not yet reviewed), ISO/IEC 27701:2025 privacy information management, controls relevant to AI systems (44 rows: mapping not yet reviewed), California CCPA as amended by the CPRA, business duties relevant to AI systems (22 rows: mapping not yet reviewed), UK FCA AI control library, twelve control domains (20 rows: mapping not yet reviewed).

Built on [`opencomplai-core`](https://pypi.org/project/opencomplai-core/) — the same
deterministic, rule-based risk engine, with a rich terminal UX.

Not sure whether the EU AI Act applies to your AI system? [Try the free EU AI Act checker](https://opencomplai.com/resources/eu-ai-act-checker?utm_source=pypi&utm_medium=description&utm_campaign=checker-launch): rules-based, a few minutes, not legal advice.

## Install

```bash
pip install opencomplai-cli
```

This pulls in `opencomplai-core[reports]` automatically. To install the full suite
(engine + CLI) in one step, use the [`opencomplai`](https://pypi.org/project/opencomplai/)
meta-package instead.

## Core commands

| Command | What it does |
|---|---|
| `opencomplai init` | Scaffold a `system-manifest.json` for your project |
| `opencomplai scan` | Corroborate the manifest against your code and report discrepancies |
| `opencomplai check` | Run the compliance gate and write `compliance-artifact.json` |
| `opencomplai push` | Publish a signed artifact (scan status or Annex IV dossier) to the Premium Dashboard |
| `opencomplai checker` | Run the interactive EU AI Act applicability checker |
| `opencomplai gaps` | Print a gap report for every target framework, the EU AI Act by default (informational — never gates CI) |
| `opencomplai diff` | Compare two artifacts or gap reports: added, removed and changed verdicts and the rule-set version delta (`--fail-on-regression` exits 1 on a worse status) |
| `opencomplai scope` | Answer a framework pack's scope questions and list the requirements the answers take out |
| `opencomplai scaffold` | Write a framework pack's fill-in documents (`--list` shows them) |
| `opencomplai recommend` | Write copy-paste remediation templates for Missing/Partial gap-report rows |
| `opencomplai report` | Render a single shareable HTML/PDF compliance report |
| `opencomplai eval` | Run safety, bias, and data-leakage pipeline evaluators |
| `opencomplai validate-manifest` | Validate a `system-manifest.json` against the required schema; deep-checks an `agent_inventory` block |
| `opencomplai serve` | Start a localhost-only scan dashboard (not Pro/SaaS) |
| `opencomplai approve` | Mint a signed HITL approval token for a `HALTED_PENDING_REVIEW` system |
| `opencomplai resume` | Resume a `HALTED_PENDING_REVIEW` system with a signed approval token |
| `opencomplai accept` | Write a signed, committable record accepting a system's high-risk classification |
| `opencomplai verify-output` | Verify an AI output claim against ground-truth sources |
| `opencomplai verify` | Verify a signed artifact (`--kind` artifact, dossier, oversight-log, incident-log, agent-log, agent-attestation, deployer-pack or evidence-package; `--expect KEY=VALUE` adds offline checks) |
| `opencomplai export` | Write one neutral evidence package (JSON, or a flat CSV with `--format csv`) from a `compliance-artifact.json`, with the signed artifact embedded unchanged; `--sign` signs the package |
| `opencomplai version` | Show the installed Opencomplai version |
| `opencomplai info` | Show full package metadata (`pip show`-style, across the whole suite) |

Also available as command groups (`opencomplai <group> --help` for their own subcommands):
`docs` (Annex IV dossier generation), `instructions` (Art. 13 instructions-for-use), `deployer-pack` (seal instructions-for-use into a hash-named, offline-verifiable pack; `deployer-pack import` records a provider's pack as upstream evidence), `risk` (risk classification), `sync` (metadata sync),
`keys` (signing-key rotation, `keys register`), `webhook` (`webhook send`: a signed or Slack message with the check result, opt-in), `ai` (optional AI-intent plugin configuration), `controls`
(control-register status), `fria` (fundamental rights impact assessment), `qms` (Art. 17 quality-management-system documents), `dashboard` (Premium Dashboard connection management),
`incident` (incident records and deadline clocks),
`agents` (declared agent inventory: list, cross-check against a scan, report; `agents attest` signs an agent mandate attestation),
`attestations` (`attestations pull` writes the attestation bundle `check --attestations-file` reads),
`generate` (`generate model-card`, `impact-assessment`, `oscal` and `common-controls`: documents and exports from the manifest and the artifact)
and `rules` (rule-set history: `opencomplai rules changelog`).
Per-command pages are at <https://docs.opencomplai.com/cli/>.

`gaps`, `report` and `recommend` accept `--sort priority` to list rows by regulatory deadline, then
severity (Missing first), then fix effort (S, M, L); the default is `--sort article`. Met rows come last,
rows without a known deadline or effort sort after dated ones, and effort is a rough engineering
estimate. `gaps -o json` adds a top-level `backlog` block under `--sort priority`; the `articles` list
keeps article order.

Run `opencomplai --help` for the full command list, or `opencomplai <command> --help` for
options.

## Quick start

The self-serve path: mint a key on the dashboard, export two env vars, sign a scan, push it.

```bash
# 1. Scaffold a manifest for your project
opencomplai init

# 2. Cross-check the manifest against your source tree
opencomplai scan --manifest system-manifest.json --repo-root .

# 3. Get an API key from the dashboard's /connect page (Projects -> your
#    project -> Connect), then export it alongside the dashboard's ingest URL
export OPENCOMPLAI_API_KEY=ock_...
export OPENCOMPLAI_DASHBOARD_URL=https://your-dashboard-host/api/ingest

# 4. Run the compliance gate and sign the artifact (writes compliance-artifact.json)
opencomplai check --sign

# 5. Push the signed artifact to the dashboard
opencomplai push
```

Following this start-to-finish lands the scan on the dashboard's `/systems` page for that
project. `/connect` also generates ready-to-paste GitHub Actions / GitLab CI snippets that
wire the same two env vars into a pipeline — see
[CI integration](https://docs.opencomplai.com/guides/ci-integration/).

`opencomplai check` is the canonical CI gate. Its exit code is contractual:

| Exit code | Meaning |
|---|---|
| `0` | PASS |
| `1` | CONTROL_FAIL |
| `2` | VALIDATION_FAIL |
| `3` | POLICY_BLOCK |
| `4` | TRAP_DETECTED |

So you can wire it straight into CI:

```bash
opencomplai check || exit $?
```

`check` can also write CI reports from the same verdict, without changing the exit code:
`--report-junit PATH` (JUnit XML), `--sarif-output PATH` (SARIF 2.1.0 of the verdict, not scan
evidence) and `--summary-md PATH` (Markdown job summary).

To publish an Annex IV dossier instead of (or in addition to) a scan-status artifact, run
`opencomplai docs generate --system-id ... --push` — same `OPENCOMPLAI_API_KEY` /
`OPENCOMPLAI_DASHBOARD_URL` as `opencomplai push` above.

## Optional: AI intent analysis

Install the [`opencomplai-ai`](https://pypi.org/project/opencomplai-ai/) plugin to unlock
the `--ai-intent` flag, which classifies how each AI callsite is actually used:

```bash
pip install opencomplai-ai
opencomplai scan --ai-intent   # deterministic matcher (codebert-onnx), no download
```

The default model is the deterministic `codebert-onnx` matcher. A local GGUF LLM is
opt-in (`--ai-model qwen2.5-coder-1.5b` or `opencomplai ai configure`) and needs
`pip install 'opencomplai-ai[deep]'`; without it that scan prints `AI intent skipped`.

## Documentation

Full CLI reference and guides at **[docs.opencomplai.com](https://docs.opencomplai.com)**.

## License

AGPL-3.0-only. See [LICENSE](https://www.gnu.org/licenses/agpl-3.0).
