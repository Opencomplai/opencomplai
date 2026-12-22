# Getting Started

Welcome to Opencomplai — an open-source AI compliance toolkit for AI engineering teams. It evaluates the EU AI Act natively and derives a NIST AI RMF 1.0 view from the same evidence, though some rows in each still await external review of their mapping (see [Frameworks](../frameworks/index.md)). 24 frameworks by status, evaluated, mapping pending external review: EU AI Act (5 rows: mapping not yet reviewed), NIST AI RMF 1.0 (34 rows: mapping not yet reviewed), ISO/IEC 42001:2023 AI management system (21 rows: mapping not yet reviewed), ISO/IEC 27090:2026 AI security guidance (15 rows: mapping not yet reviewed), ISO/IEC 27001:2022 information security management (118 rows: mapping not yet reviewed), SOC 2 Trust Services Criteria (not a SOC 2 report) (61 rows: mapping not yet reviewed), NIS2 Directive (EU) 2022/2555 cybersecurity measures (21 rows: mapping not yet reviewed), DORA Regulation (EU) 2022/2554 digital operational resilience (37 rows: mapping not yet reviewed), EBA Guidelines on ICT, outsourcing and loan origination (25 rows: mapping not yet reviewed), EIOPA Opinion on AI governance and risk management (8 rows: mapping not yet reviewed), GDPR Regulation (EU) 2016/679, duties relevant to AI systems (21 rows: mapping not yet reviewed), Cyber Resilience Act Regulation (EU) 2024/2847 (63 rows: mapping not yet reviewed), ETSI EN 304 223 baseline cyber security for AI (72 rows: mapping not yet reviewed), ISO/IEC 42005:2025 AI system impact assessment (20 rows: mapping not yet reviewed), ISO/IEC 23894:2023 AI risk management guidance (23 rows: mapping not yet reviewed); beta: UK agentic AI controls (FCA-aligned) (8 rows: mapping not yet reviewed), OWASP Top 10 for LLM Applications (2025) (10 rows: mapping not yet reviewed), OWASP Top 10 for Agentic Applications (2026) (10 rows: mapping not yet reviewed), Colorado ADMT Act (SB 26-189, C.R.S. 6-1-1701 to 6-1-1709) (10 rows: mapping not yet reviewed), NYC Local Law 144 of 2021, automated employment decision tools (8 rows: mapping not yet reviewed), California CCPA regulations on ADMT and risk assessments (CPPA) (9 rows: mapping not yet reviewed), ISO/IEC 27701:2025 privacy information management, controls relevant to AI systems (44 rows: mapping not yet reviewed), California CCPA as amended by the CPRA, business duties relevant to AI systems (22 rows: mapping not yet reviewed), UK FCA AI control library, twelve control domains (20 rows: mapping not yet reviewed).

## What is Opencomplai?

Opencomplai helps you:

- **Classify risk** — determine whether your AI system is Unacceptable, High, Limited, or Minimal risk under the EU AI Act.
- **Generate evidence** — produce structured, auditable evidence bundles from project inputs and automated checks.
- **Gate CI/CD** — run compliance checks on every commit with predictable exit codes that block or pass your pipeline.

This is not a document processing or file upload platform. It is a compliance toolkit for AI system providers.

## Start here

1. **[Requirements](requirements.md)** — Python 3.11+ and (optionally) Docker.
2. **[Installation](installation.md)** — install the CLI and SDK.
3. **[Quick Start](quick-start.md)** — initialise a manifest and run your first compliance check in under 15 minutes.

## Core workflow

```text
opencomplai init        creates system-manifest.json
opencomplai checker     records your role and risk tier in the manifest
opencomplai check       reads manifest, evaluates rules, writes compliance-artifact.json
                        (add --scan and --with-gaps to scan your code and attach the gap report)
opencomplai gaps        prints the per-article Met / Partial / Missing / Unverified list
opencomplai recommend   writes a fill-in template for every open row
opencomplai report      renders one shareable HTML or PDF report
```

`compliance-artifact.json` is the machine-readable status artifact consumed by your CI gate. It is
signed only when you pass `--sign` (or `--sign-if-available`) and a signing key exists.

A bare `check` returns a verdict and the failed control ids. The [Quick Start](quick-start.md) shows how to
get from there to a real gap list, and its [Reading your result](quick-start.md#reading-your-result) section
explains each result value and the common failed controls.

## Next steps

- **Reading a result** — [Reading your result](quick-start.md#reading-your-result) · [First Project](first-project.md) (a CI gate on a small hiring service, with the gap list) · [Worked example: credit scoring](credit-scoring-example.md) (a non-hiring system, with the checker answers that fit it)
- **CLI reference** — [init](../cli/init.md) · [check](../cli/check.md) · [gaps](../cli/gaps.md) · [recommend](../cli/recommend.md) · [validate-manifest](../cli/validate-manifest.md) · [exit codes](../cli/exit-codes.md)
- **SDK quickstart** — [Python SDK](../sdk/quickstart.md)
- **Full Docker deployment** — [Deployment Quickstart](../deployment/quickstart.md)
- **Understand the output** — [Core Concepts](../concepts/risk-levels.md)
- **Not sure if the EU AI Act applies to you?** — [EU AI Act Checker](eu-ai-act-checker.md) (runs in the browser, no account needed)
- **Verify your declared purpose matches your code** — [Detect AI in your code](scanner.md)
