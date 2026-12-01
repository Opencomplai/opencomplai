<!--
DRAFT 0.1 · 27 Nov 2026 · Docs & DevRel
Target path in the enterprise repo: docs/src/getting-started/uk-agentic-quickstart.md
Deliverable 5 ("quickstart.md"). Commands use the existing 0.16.0 CLI surface plus the planned UK_AGENTIC key.
Not runnable until 0.17.0 exists. Every TBD marker is in OPEN-QUESTIONS.md.
-->

# Quick start: UK agentic checks (beta)

Run the eight UK agentic checks on your own agents in about ten minutes. The pack reports what your manifest
and repository declare. It is not legal advice, an audit or a certification, and its wording is pending legal
review.

## 1. Install

Provisional (D3): open-source path, 0.17.0 targeted for Fri 11 Dec 2026.

```bash
pip install --upgrade "opencomplai==0.17.0"
opencomplai --version
```

!!! note "Provisional (D3): enterprise-only variant"
    This page is written for the open-source path (working default D3). If `UK_AGENTIC` ships in the enterprise
    edition only, the public `opencomplai` package will not include the pack, the demo will not be in the public
    repository, and the install line is the enterprise distribution's. <!-- TBD: enterprise install line and demo location if D3 = enterprise-only; coordinator + Python Engineer -->
    <!-- Replacement text for D3 = enterprise-only: agentic-docs/not-for-repo/variants/d3-enterprise-only.md (not in repo) -->


## 2. Try the demo first

Provisional (D3): the demo is in the public repository.

```bash
git clone https://github.com/Opencomplai/opencomplai.git
cd opencomplai/examples/uk-agentic-demo/before
opencomplai check --gate UK_AGENTIC --scan --with-gaps
echo $?
cd ../after
opencomplai check --gate UK_AGENTIC --scan --with-gaps
echo $?
```

Both runs exit `0`: in the beta UKA-01 never fails the gate. In `before/`, the UK section of the output reads:

```text
UK_AGENTIC (beta) gate: passed (fail_on missing)
  UKA-01  WARN  Approval gate or value limit for money and credit actions [warn-only] (unclassified_money_tool)
  UKA-02  PASS  Agent action logging
  UKA-03  PASS  Agent inventory and mandates
  UKA-04  PASS  Stop control
  UKA-05  N/A   AI disclosure for consumer-facing agents
  UKA-06  PASS  Accountable owner [warn-only]
  UKA-07  PASS  Model provider fallback [warn-only]
  UKA-08  N/A   Approval references for approval-gated tools [warn-only]
```
<!-- Real capture: pe-handoff/uk-agentic-samples (feat/uk-agentic-pack 28392465, captured at 01cb2e3f, 0.17.0 wheels) -->

The demo agent's `refund_customer` tool has no `action_class`, no approval gate and no limit, so UKA-01 shows a
warning. UKA-01 is warn-only in the beta, so the run still exits 0. The only change in `after/` is the UKA-01 fix:
`"action_class": "payment"` and `"requires_approval": true` on the tool. No limit is needed: the approval gate alone
clears the warning. In `after/`, UKA-01 reads `PASS`, and so does UKA-08 (the tool now requires approval and its
logged actions carry an approval reference); the other lines are unchanged. `N/A` means nothing is in scope for that
check. `PASS` means *declared, not verified*.

`--gate UK_AGENTIC` adds `UK_AGENTIC` as a target by itself, so the demo needs no `compliance_targets` entry
(provisional until the code lands).

## 3. Describe your agents

If your manifest has no `agent_inventory` yet, see [Agents](../concepts/agents.md). Then add the UK fields
your agents need:

| If the agent… | Add |
|---|---|
| can pay, refund, lend, trade or transfer | `action_class` on the tool, and `requires_approval: true` or a mandate limit |
| has any tool with side effects | `logging.decision_log_ref`, a `mandate`, a `stop_control` |
| talks to consumers | `consumer_facing: true` and `disclosures` |
| any agent | `autonomy`, `accountability` roles, a `fallback` model |

Field details: [UK agentic manifest fields](../reference/uk-agentic-manifest-fields.md).

All the new fields are optional (provisional until the code lands). You do not need to add `UK_AGENTIC` to
`compliance_targets` when you gate on it: `--gate UK_AGENTIC` adds it. To see UKA rows without a gate, add it to
`compliance_targets` or pass `--target` (which replaces the manifest's targets, so list `EU_AI_ACT` too).

## 4. Look before you gate

```bash
opencomplai agents check
opencomplai check --scan --with-gaps --target EU_AI_ACT --target UK_AGENTIC
```

`agents check` finds inventory errors that would make UKA-03 Missing. `check --with-gaps` lists every UKA row
without changing the exit code. Fix the Missing rows first. Partial is the best a row can read: it means
"declared, not verified". A check with nothing in scope prints `N/A`. Without `--scan`, UKA-03 adds the warning `scan_not_run`, because it
cannot look for undeclared agents. If you have approval-gated tools but supply no decision log (`--agent-log`), UKA-08
prints `NOT EVALUATED`.

## 5. Gate in CI

Add an `opencomplai.yaml` at the repository root:

```yaml
gate:
  frameworks: [UK_AGENTIC]
  fail_on: missing
```

Keep the default `fail_on: missing` (recommended). With `partial`, a fail-capable check (UKA-02 to UKA-05) that
shows WARN also fails the build; a check showing PASS never fails, at any level (PASS means declared, not verified). UKA-01
(in the beta) and UKA-06 to UKA-08 never fail the gate.

In the beta only UKA-02 to UKA-05 can fail the build. UKA-01, 06, 07 and 08 are warn only (provisional, awaiting
Haytham); UKA-01 may be promoted later for classified money tools. UK waivers are GA only: in the beta an `excluded` entry for
a UK check is rejected when the manifest loads (exit 2).

## 6. Show your customers

```bash
opencomplai agents report --profile uk --format markdown --output agents-uk.md
```

Provisional until the code lands. `--profile uk` prints a one-page summary of each agent's autonomy, tools,
limits, stop control, disclosures, owners and UKA results, for your customer's accountable executive. Formats are `markdown` and `json`; PDF is not in 0.17.0. Without
`--scan-report`, UKA-03 in the report carries the warning `scan_not_run`.

## Next

- [UK agentic (beta)](../frameworks/uk-agentic.md): every check, its inputs and how to fix it.
- [Upgrading to 0.17](upgrading-to-0.17.md): older CLIs reject manifests with the new fields.
- [Framework gates](../guides/framework-gates.md).
