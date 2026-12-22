# OpenComplAI: Compliance-as-Code for AI Pipelines

**Stop manual audits → Start shipping.**

OpenComplAI brings AI compliance directly into your CI/CD pipeline, turning fragmented legal mandates into automated, machine-readable "Pre-Ship Checks." The EU AI Act is evaluated natively (a few rows still await external review of their mapping); NIST AI RMF 1.0 is evaluated from the same evidence, mapping pending external review.

## Why OpenComplAI?

Traditional GRC tools are disconnected dashboards that create "velocity tax." We shift compliance left:

- **Prevent Non-Compliance:** Gate releases by blocking builds that violate safety rules.
- **Automated Evidence:** `opencomplai check` writes `compliance-artifact.json` with evidence hashes for every run; it is signed only when you pass `--sign` and a local signing key exists.
- **Frameworks Side by Side:** Assess one system against the EU AI Act and NIST AI RMF 1.0 side by side (`compliance_targets` in the manifest, or `opencomplai gaps --target EU_AI_ACT --target NIST_AI_RMF`). The EU AI Act is evaluated natively; NIST AI RMF is re-projected per subcategory from that same EU AI Act evidence, with a native check on thirteen subcategories, and takes attestations where that evidence is silent (see [NIST AI RMF](concepts/nist-ai-rmf.md)). ISO/IEC 42001 and ISO/IEC 27090 (AI security guidance) are native packs of attestation rows that read Unverified until you record an attestation under `framework_inputs` (`--target ISO_IEC_42001`, `--target ISO_IEC_27090`); see [Framework mappings](frameworks/mappings.md) for how the three relate. Eleven more native packs work the same way: ISO/IEC 27001, SOC 2, NIS2, DORA, EBA, EIOPA, GDPR, the Cyber Resilience Act, ETSI EN 304 223, ISO/IEC 42005 and ISO/IEC 23894 (see [More framework packs](frameworks/more-packs.md)); `gaps --map-to DORA|EBA` still adds a low-confidence citation per EU AI Act article (see [Mapped regimes](concepts/mapped-regimes.md)). Standing line: 24 frameworks by status, evaluated, mapping pending external review: EU AI Act (5 rows: mapping not yet reviewed), NIST AI RMF 1.0 (34 rows: mapping not yet reviewed), ISO/IEC 42001:2023 AI management system (21 rows: mapping not yet reviewed), ISO/IEC 27090:2026 AI security guidance (15 rows: mapping not yet reviewed), ISO/IEC 27001:2022 information security management (118 rows: mapping not yet reviewed), SOC 2 Trust Services Criteria (not a SOC 2 report) (61 rows: mapping not yet reviewed), NIS2 Directive (EU) 2022/2555 cybersecurity measures (21 rows: mapping not yet reviewed), DORA Regulation (EU) 2022/2554 digital operational resilience (37 rows: mapping not yet reviewed), EBA Guidelines on ICT, outsourcing and loan origination (25 rows: mapping not yet reviewed), EIOPA Opinion on AI governance and risk management (8 rows: mapping not yet reviewed), GDPR Regulation (EU) 2016/679, duties relevant to AI systems (21 rows: mapping not yet reviewed), Cyber Resilience Act Regulation (EU) 2024/2847 (63 rows: mapping not yet reviewed), ETSI EN 304 223 baseline cyber security for AI (72 rows: mapping not yet reviewed), ISO/IEC 42005:2025 AI system impact assessment (20 rows: mapping not yet reviewed), ISO/IEC 23894:2023 AI risk management guidance (23 rows: mapping not yet reviewed); beta: UK agentic AI controls (FCA-aligned) (8 rows: mapping not yet reviewed), OWASP Top 10 for LLM Applications (2025) (10 rows: mapping not yet reviewed), OWASP Top 10 for Agentic Applications (2026) (10 rows: mapping not yet reviewed), Colorado ADMT Act (SB 26-189, C.R.S. 6-1-1701 to 6-1-1709) (10 rows: mapping not yet reviewed), NYC Local Law 144 of 2021, automated employment decision tools (8 rows: mapping not yet reviewed), California CCPA regulations on ADMT and risk assessments (CPPA) (9 rows: mapping not yet reviewed), ISO/IEC 27701:2025 privacy information management, controls relevant to AI systems (44 rows: mapping not yet reviewed), California CCPA as amended by the CPRA, business duties relevant to AI systems (22 rows: mapping not yet reviewed), UK FCA AI control library, twelve control domains (20 rows: mapping not yet reviewed). See [Frameworks](frameworks/index.md).

## How It Works (The 3-Minute Setup)

1. **Define:** Create a compliance manifest for your model (`opencomplai init`, then `opencomplai checker --write-manifest system-manifest.json` to record your role and risk tier).
2. **Integrate:** Add the OpenComplAI action to your GitHub pipeline, or run `opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci` in any CI.
3. **Ship:** Get an automated "Pass/Fail" result before your code ever hits production. When it fails, `opencomplai gaps` lists what is Met, Partial, Missing or Unverified per EU AI Act article and `opencomplai recommend` writes a fill-in template for each open row.

```yaml
- uses: Opencomplai/opencomplai-action@v1
  with:
    manifest: system-manifest.json
    strict: "true"
```

`strict: "true"` adds `--with-gaps --scan --fail-on major --require-exemption-record --sign-if-available` and posts the summary on the pull request. `--scan` runs the code scan and `--with-gaps` adds the per-article gap report; `--scan-mode` only sets the exit-code policy. On a high-risk system this exits `1` until every gap is closed, and `EU_AIA_ART6_PROFILING` never clears in 0.17.0 and 0.18.0, so while you close gaps you can add `fail-on-error: "false"` to report without failing the job. See [Reading your result](getting-started/quick-start.md#reading-your-result) for what each result and failed control means.

[**Check out our Dummy Repo (Sandbox)**](https://github.com/Opencomplai/opencomplai/tree/main/examples/gate-demo) – *Five fictional systems, one per gate outcome (exit codes 3, 4, 1, 1, 0). Illustrative sandbox, not legal advice. It does not scan code.*

## Core Components

- **[opencomplai-core](https://pypi.org/project/opencomplai-core/)** — the rule engine that evaluates compliance controls and produces structured results.
- **[opencomplai-cli](https://pypi.org/project/opencomplai-cli/)** — the developer interface for creating manifests and running checks locally and in CI.
- **[opencomplai](https://pypi.org/project/opencomplai/)** (Python SDK meta-package) — the programmatic interface for embedding checks into internal tooling.

## Quick Start

Get your first compliance check running in **under 15 minutes**:

[Quick Start](getting-started/quick-start.md) — install the CLI, initialise a manifest, run your first compliance check, and get a per-article gap list with next steps. For a worked example on a small hiring service, see [First Project](getting-started/first-project.md); for credit scoring, see [Worked example: credit scoring](getting-started/credit-scoring-example.md).

## Community & Feedback

!!! tip "Join the developer community"
    **[Join our Developer Discord](https://discord.gg/egjX5JgQJ)** — the fastest place to get help with EU AI Act workflows, CI/CD integration, and feedback.

The CLI and engine are open source; the hosted dashboard is in private beta. If you are an AI engineer or ML platform lead, we want your feedback.

See **[Support & Community](community/support.md)** for Discord, GitHub issue templates, security reporting, and all contact options.
