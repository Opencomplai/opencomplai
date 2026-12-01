# UK agentic pack demo (beta)

Two copies of one small system with a single customer-support agent. Run the
UK agentic gate in each folder:

```bash
cd before && opencomplai check --gate UK_AGENTIC --scan   # exit 0, UKA-01 warns
cd ../after && opencomplai check --gate UK_AGENTIC --scan # exit 0, no warnings
```

Needs opencomplai 0.17.0 or later. The manifests here use the new agent fields,
and an older CLI rejects them (exit 2, `Extra inputs are not permitted`), so
upgrade every CLI that reads a manifest you share before you copy these fields.

`--gate UK_AGENTIC` adds the UK_AGENTIC target by itself. `--scan` lets UKA-03
compare the inventory with the code (`src/`, `requirements.txt`); without it
UKA-03 warns `scan_not_run`. Both folders meet UKA-02 to UKA-05, so both runs
pass the gate.

## Both folders

- The agent declares `stop_control` (`halt_state`, the runbook in
  `docs/runbooks/stop-agent.md`, `last_tested: 2026-11-20`), so UKA-04 passes.
- Decision log (`agent-log.jsonl`, written with the Python SDK), mandate,
  accountable roles and a fallback model on a second provider are declared.
  The agent is not consumer-facing, so UKA-05 is not in scope.

## before/

- `refund_customer` has side effects and no `action_class`, approval or limit.
  Its name matches the money keywords, so UKA-01 is WARN with
  `unclassified_money_tool`. UKA-01 is warn-only in the
  beta, so the gate still passes: exit 0.
- No tool requires approval, so UKA-08 is not in scope.

## after/

- `refund_customer` declares `action_class: payment` and
  `requires_approval: true`. An approval gate is enough for UKA-01 (a value
  limit in `mandate.limits` is the other way to clear it), so the warning
  clears: exit 0.
- `agent-log.jsonl` records the refund with `approval_ref: APPROVAL-1042`, so
  UKA-08 records the reference.

PASS means declared, not verified: the beta never reports a check as met.

## resilience/

A minimal fake support agent and a `Target` for the agentic resilience test pack
(`python -m opencomplai.resilience run support_agent_resilience:TARGET`, run from
that folder). It injects seven faults and writes a results file you can sign. It
does not change the gate result above. See `docs/src/guides/agentic-resilience-tests.md`.

**The date goes stale.** `last_tested` is a fixed date. About 90 days after it
(from 19 Feb 2027) UKA-04 starts to warn with `stop_control_untested`; the
gate still passes. Update the date (and the runbook) to clear it. The mandate
expires on 30 Nov 2027, and UKA-03 warns `mandate_expiring` from 31 Oct 2027.
