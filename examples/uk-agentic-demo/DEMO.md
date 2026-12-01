# Demo: a payment agent with no approval gate (UK agentic pack, beta)

An agent whose `refund_customer` tool can start a payment with no human approval
step and no value limit. What the CLI says about it, and what it fixes. Needs
opencomplai 0.17.0 or later. Run each command from this folder.

## What this demo can and cannot show

- **Cannot:** fail the build on UKA-01 itself. UKA-01 (approval gate or value
  limit for money and credit actions) is warn-only in the beta, by design. A
  missing gate prints WARN and exits 0. No flag changes that:
  `--gate-fail-on partial` and `--gate-fail-on unverified` also exit 0 on it
  (the CLI warns that UK_AGENTIC rows are Partial at most).
- **Can:** show the warning on the unguarded agent, show it clear when the gate
  is declared, and show the build failing (exit 1) on a gating check in the same
  pack. The gating checks are UKA-02 to UKA-05. The failing example below uses
  UKA-04 (no stop control).
- PASS means declared, not verified. The beta never reports a check as met.

## 1. The agent with no gate: `before/` warns, exit 0

```bash
cd before
opencomplai check --gate UK_AGENTIC --scan
echo $?
```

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

  result:       PASS
0
```

`refund_customer` has side effects and no `action_class`, so the CLI classes it
from its name and warns `unclassified_money_tool`. If the manifest says
`"action_class": "payment"` and still declares no gate and no limit, the code is
`no_gate_no_limit`. Both are WARN.

## 2. The fix: `after/` clears the warning, exit 0

```bash
cd ../after
opencomplai check --gate UK_AGENTIC --scan
echo $?
```

```text
UK_AGENTIC (beta) gate: passed (fail_on missing)
  UKA-01  PASS  Approval gate or value limit for money and credit actions [warn-only]
  UKA-02  PASS  Agent action logging
  UKA-03  PASS  Agent inventory and mandates
  UKA-04  PASS  Stop control
  UKA-05  N/A   AI disclosure for consumer-facing agents
  UKA-06  PASS  Accountable owner [warn-only]
  UKA-07  PASS  Model provider fallback [warn-only]
  UKA-08  PASS  Approval references for approval-gated tools [warn-only]

  result:       PASS
0
```

The only change is two lines on the tool in `system-manifest.json`
(`diff before/system-manifest.json after/system-manifest.json`):

```diff
             "scope": "Refund a customer order to the original payment method",
-            "side_effects": true
+            "side_effects": true,
+            "action_class": "payment",
+            "requires_approval": true
```

A value limit also clears UKA-01 (the pack accepts either). Declare it in the
agent's mandate, with the tool classed as `payment`:

```json
"mandate": { "limits": { "max_value_per_action": 250, "currency": "GBP" } }
```

UKA-08 then reads the decision log: the refund in `after/agent-log.jsonl`
carries `approval_ref: APPROVAL-1042`, so the approval is on record.

## 3. A build that fails: `ungoverned/` exit 1

Same agent, with the refund tool classed `payment`, no gate, no limit, and no
declared stop control. `ungoverned/system-manifest.json` is the only file in that
folder; it reads the evidence files in `before/`.

```bash
cd ../ungoverned
opencomplai check --gate UK_AGENTIC --repo-root ../before --agent-log ../before/agent-log.jsonl
echo $?
```

```text
UK_AGENTIC (beta) gate: failed (fail_on missing)
  UKA-01  WARN  Approval gate or value limit for money and credit actions [warn-only] (no_gate_no_limit)
  UKA-02  PASS  Agent action logging
  UKA-03  WARN  Agent inventory and mandates (scan_not_run)
  UKA-04  FAIL  Stop control (no_stop_control)
  UKA-05  N/A   AI disclosure for consumer-facing agents
  UKA-06  PASS  Accountable owner [warn-only]
  UKA-07  PASS  Model provider fallback [warn-only]
  UKA-08  N/A   Approval references for approval-gated tools [warn-only]

  result:       CONTROL_FAIL
  failed_controls: UK_AGENTIC:UKA-04
1
```

UKA-01 still only warns (`no_gate_no_limit`). The build fails because an agent
that can move money has no stop control, which UKA-04 gates. Add the
`stop_control` block from `before/system-manifest.json` and it passes again.
To put the same gate in CI, run the command above as a build step: exit 1 stops
the job.

Output trimmed to the gate table and result lines; the CLI also prints a few
notices (no checker session, no eval set, scan coverage) that do not change the
verdict.
