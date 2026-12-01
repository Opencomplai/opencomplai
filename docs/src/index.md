# OpenComplAI: Compliance-as-Code for AI Pipelines

**Stop manual audits → Start shipping.**

OpenComplAI brings AI compliance directly into your CI/CD pipeline, turning fragmented legal mandates into automated, machine-readable "Pre-Ship Checks." The EU AI Act is evaluated natively (a few rows still await external review of their mapping); NIST AI RMF 1.0 is derived from the same evidence.

## Why OpenComplAI?

Traditional GRC tools are disconnected dashboards that create "velocity tax." We shift compliance left:

- **Prevent Non-Compliance:** Gate releases by blocking builds that violate safety rules.
- **Automated Evidence:** `opencomplai check` writes `compliance-artifact.json` with evidence hashes for every run; it is signed only when you pass `--sign` and a local signing key exists.
- **Frameworks Side by Side:** Assess one system against the EU AI Act and NIST AI RMF 1.0 side by side (`compliance_targets` in the manifest, or `opencomplai gaps --target EU_AI_ACT --target NIST_AI_RMF`). The EU AI Act is evaluated natively; NIST AI RMF is re-projected per subcategory from that same EU AI Act evidence, with no scanner of its own, and takes attestations where that evidence is silent (see [NIST AI RMF](concepts/nist-ai-rmf.md)). ISO/IEC 42001 and ISO/IEC 27090 (AI security guidance) are native packs of attestation rows that read Unverified until you record an attestation under `framework_inputs` (`--target ISO_IEC_42001`, `--target ISO_IEC_27090`); see [Framework mappings](frameworks/mappings.md) for how the three relate. Eleven more native packs work the same way: ISO/IEC 27001, SOC 2, NIS2, DORA, EBA, EIOPA, GDPR, the Cyber Resilience Act, ETSI EN 304 223, ISO/IEC 42005 and ISO/IEC 23894 (see [More framework packs](frameworks/more-packs.md)); `gaps --map-to DORA|EBA` still adds a low-confidence citation per EU AI Act article (see [Mapped regimes](concepts/mapped-regimes.md)). Standing line: 16 frameworks by status, evaluated: EU AI Act (5 rows: mapping not yet reviewed), NIST AI RMF 1.0 (9 rows: mapping not yet reviewed), ISO/IEC 42001:2023 AI management system (3 rows: mapping not yet reviewed), ISO/IEC 27090:2026 AI security guidance (4 rows: mapping not yet reviewed), ISO/IEC 27001:2022 information security management (118 rows: mapping not yet reviewed), SOC 2 Trust Services Criteria (not a SOC 2 report) (61 rows: mapping not yet reviewed), NIS2 Directive (EU) 2022/2555 cybersecurity measures (21 rows: mapping not yet reviewed), DORA Regulation (EU) 2022/2554 digital operational resilience (37 rows: mapping not yet reviewed), EBA Guidelines on ICT, outsourcing and loan origination (25 rows: mapping not yet reviewed), EIOPA Opinion on AI governance and risk management (8 rows: mapping not yet reviewed), GDPR Regulation (EU) 2016/679, duties relevant to AI systems (21 rows: mapping not yet reviewed), Cyber Resilience Act Regulation (EU) 2024/2847 (63 rows: mapping not yet reviewed), ETSI EN 304 223 baseline cyber security for AI (72 rows: mapping not yet reviewed), ISO/IEC 42005:2025 AI system impact assessment (20 rows: mapping not yet reviewed), ISO/IEC 23894:2023 AI risk management guidance (23 rows: mapping not yet reviewed); beta: UK agentic AI controls (FCA-aligned) (8 rows: mapping not yet reviewed). See [Frameworks](frameworks/index.md).

## How It Works (The 3-Minute Setup)

1. **Define:** Create a compliance manifest for your model.
2. **Integrate:** Add the OpenComplAI action to your GitHub/GitLab pipeline.
3. **Ship:** Get an automated "Pass/Fail" result before your code ever hits production.

[**Check out our Dummy Repo (Sandbox)**](https://github.com/Opencomplai/opencomplai/tree/main/examples/gate-demo) – *Five fictional systems, one per gate outcome (exit codes 3, 4, 1, 1, 0). Illustrative sandbox, not legal advice. It does not scan code.*

## Core Components

- **[opencomplai-core](https://pypi.org/project/opencomplai-core/)** — the rule engine that evaluates compliance controls and produces structured results.
- **[opencomplai-cli](https://pypi.org/project/opencomplai-cli/)** — the developer interface for creating manifests and running checks locally and in CI.
- **[opencomplai](https://pypi.org/project/opencomplai/)** (Python SDK meta-package) — the programmatic interface for embedding checks into internal tooling.

## Quick Start

Get your first compliance check running in **under 15 minutes**:

[Quick Start](getting-started/quick-start.md) — install the CLI, initialise a manifest, and run your first compliance check.

## Community & Feedback

!!! tip "Join the developer community"
    **[Join our Developer Discord](https://discord.gg/egjX5JgQJ)** — the fastest place to get help with EU AI Act workflows, CI/CD integration, and feedback.

The CLI and engine are open source; the hosted dashboard is in private beta. If you are an AI engineer or ML platform lead, we want your feedback.

See **[Support & Community](community/support.md)** for Discord, GitHub issue templates, security reporting, and all contact options.
