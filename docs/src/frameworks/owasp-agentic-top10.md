# OWASP Agentic Top 10 (beta)

!!! warning "Beta, pending review"
    `OWASP_AGENTIC_TOP10` is a beta pack. Its row titles, notes and links are this project's own drafts and have not
    been reviewed. Nothing here is an audit, a certification or a legal assessment, and a passing result does not
    mean an agent is safe.

## What it is

New in 0.18.0, as a beta pack.

The OWASP Top 10 for Agentic Applications (2026 list, published December 2025) names ten risks of AI agents that plan,
call tools and act: ASI01 to ASI10, from agent goal hijack to rogue agents. It is published by the OWASP GenAI Security
Project at <https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/>. Opencomplai carries it
as the native target `OWASP_AGENTIC_TOP10`, with ten rows. Each row uses OWASP's id and keeps the OWASP name in its
`source` field, with a short title and a note written for this project. OWASP's descriptions are not reproduced; read
them at the link above. The list is new, so check the ids and names against OWASP's page before relying on them.

## Does it apply to you

It is voluntary guidance for teams that build or run agents. It is not a legal duty, and the pack has no applicability
questions. If your system has no agent, do not target it. For the LLM-level risks, see
[OWASP LLM Top 10](owasp-llm-top10.md).

## How rows are decided

Every row takes an attestation: a statement from a person that the control is in place. Six rows also look for evidence
the engine already gathers, so a statement without evidence reads Partial rather than Met:

- **Evaluator results.** ASI01 reads the adversarial evaluator (`EVAL_ADVERSARIAL_V1`) when you supply an eval sample
  set (`--sample-set`). A failed evaluator lowers an attested row to Partial.
- **Repository files.** The shared probes for a red-team report, rate limits in code, an agent or oversight log, human
  oversight, an access control policy, supply-chain pins and an SBOM, and an AI disclosure are the same ones the other
  packs use. One found file is enough to corroborate an attested row. With no attestation, the files decide the row.

Four rows have no evidence the tool can read and take an attestation only: ASI05 (code execution), ASI06 (memory and
context), ASI07 (inter-agent communication) and ASI08 (cascading failures). They read Unverified until you attest.

Scanner findings for agent frameworks and MCP servers do not decide a row here: a finding says a framework or server is
present, not that a control is. They feed the EU AI Act rows the pack links to and the agent
inventory (see [Agents](../concepts/agents.md)). The agent log that ASI02 and ASI10 look for is the decision log
described there.

## Requirements

<!-- rows:start -->
| Requirement | Title | Evidence class | Sources | TTL days | Review |
| --- | --- | --- | --- | --- | --- |
| OWASP_AGENTIC_TOP10:ASI01 | Agent goal hijack defences | hybrid | attestation: OWASP_AGENTIC_TOP10:ASI01; evaluator: EVAL_ADVERSARIAL_V1 (corroborating); artifact: ai_red_team_report (corroborating) | 180 | mapping not yet reviewed |
| OWASP_AGENTIC_TOP10:ASI02 | Tool use limits and logging | hybrid | attestation: OWASP_AGENTIC_TOP10:ASI02; artifact: rate_limiting_config (corroborating); artifact: event_log_evidence (corroborating) | 180 | mapping not yet reviewed |
| OWASP_AGENTIC_TOP10:ASI03 | Agent identity and privilege controls | hybrid | attestation: OWASP_AGENTIC_TOP10:ASI03; artifact: policy_access_control (corroborating) | 180 | mapping not yet reviewed |
| OWASP_AGENTIC_TOP10:ASI04 | Agentic supply chain integrity | hybrid | attestation: OWASP_AGENTIC_TOP10:ASI04; artifact: ai_supply_chain_pins (corroborating); artifact: sbom_file (corroborating) | 180 | mapping not yet reviewed |
| OWASP_AGENTIC_TOP10:ASI05 | Code execution containment | organisational | attestation: OWASP_AGENTIC_TOP10:ASI05 | 365 | mapping not yet reviewed |
| OWASP_AGENTIC_TOP10:ASI06 | Memory and context poisoning defences | organisational | attestation: OWASP_AGENTIC_TOP10:ASI06 | 365 | mapping not yet reviewed |
| OWASP_AGENTIC_TOP10:ASI07 | Inter-agent communication security | organisational | attestation: OWASP_AGENTIC_TOP10:ASI07 | 365 | mapping not yet reviewed |
| OWASP_AGENTIC_TOP10:ASI08 | Cascading failure containment | organisational | attestation: OWASP_AGENTIC_TOP10:ASI08 | 365 | mapping not yet reviewed |
| OWASP_AGENTIC_TOP10:ASI09 | Human-agent trust safeguards | hybrid | attestation: OWASP_AGENTIC_TOP10:ASI09; artifact: human_oversight_construct (corroborating); artifact: transparency_notice_evidence (corroborating) | 180 | mapping not yet reviewed |
| OWASP_AGENTIC_TOP10:ASI10 | Rogue agent detection and shutdown | hybrid | attestation: OWASP_AGENTIC_TOP10:ASI10; artifact: event_log_evidence (corroborating); artifact: human_oversight_construct (corroborating) | 180 | mapping not yet reviewed |
<!-- rows:end -->

## Timeline (none)

This pack has no timeline: a community risk list without legal application dates.

## Gate in CI

```sh
opencomplai check --target OWASP_AGENTIC_TOP10 --gate OWASP_AGENTIC_TOP10 --gate-fail-on missing --repo-root .
```

The gate exits 1 when a row reads Missing. A repository with no evidence fails the six evidence-backed rows until the
evidence exists; an attestation lifts a row to Partial or Met as described above.

## Attesting

```json
{
  "compliance_targets": ["OWASP_AGENTIC_TOP10"],
  "framework_inputs": {
    "OWASP_AGENTIC_TOP10": {
      "attested": {
        "OWASP_AGENTIC_TOP10:ASI05": {
          "statement": "Agent-written code runs in a container with no network and no mounted secrets.",
          "attested_by": "Head of Compliance",
          "attested_at": "2026-11-30"
        }
      }
    }
  }
}
```

## Review status

Every row is flagged `mapping not yet reviewed`. The EU AI Act article links are this project's own, at low
confidence. A link says two requirements cover related ground; it is not a claim that meeting one meets the other.

## Disclaimer

This page describes what the tool checks. It is not an audit, certification or legal assessment. Counts are draft
estimates.
