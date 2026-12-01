# UK agentic (beta)

!!! warning "Beta, pending legal review"
    `UK_AGENTIC` is a beta pack. The check wording and every regulatory reference on this page are drafts
    pending legal review. The pack prepares evidence and reports what a repository and its manifest declare.
    Nothing here is an audit, a certification or a legal assessment, and a passing result does not mean a
    system meets any FCA rule or expectation. Ask your adviser for that.

Status labels (Partial, Missing) describe declared evidence only.

This page covers `UK_AGENTIC`, a pack of eight checks, UKA-01 to UKA-08, on the AI agents declared in a
system manifest. The checks look for engineering controls that the FCA's publications on agentic AI and AI
in financial services discuss: approval gates and value limits on money-moving tools, action logs, an agent
inventory, a stop control, consumer disclaimers, named owners, model-provider fallback and evidence of human
approval. Available from 0.17.0 (target release Fri 11 Dec 2026).

!!! note "Provisional (D3): enterprise-only variant"
    The install and demo lines on this page are written for the open-source path (working default D3). If `UK_AGENTIC` ships in the enterprise
    edition only, the public `opencomplai` package will not include the pack, the demo will not be in the public
    repository, and the install line is the enterprise distribution's. <!-- TBD: enterprise install line and demo location if D3 = enterprise-only; coordinator + Python Engineer -->
    <!-- Replacement text for D3 = enterprise-only: agentic-docs/not-for-repo/variants/d3-enterprise-only.md (not in repo) -->

!!! warning "Upgrade every CLI that reads the manifest first"
    A CLI older than 0.17.0 rejects a manifest that uses the new agent fields: it exits 2 with
    `Extra inputs are not permitted`. If the manifest is shared (developer machines, CI images, a pinned GitHub
    Action version), upgrade every CLI that reads it to 0.17.0 (`pip install --upgrade opencomplai==0.17.0`)
    before you add the fields. See [Upgrading to 0.17](../getting-started/upgrading-to-0.17.md).

## What it is

A native pack, status `beta`, with the caveat "not an audit, certification or legal assessment". Its rows are
the eight UKA checks. It reads the manifest's `agent_inventory` block (see [Agents](../concepts/agents.md))
and the new optional fields described in [UK agentic manifest fields](../reference/uk-agentic-manifest-fields.md).

Each check carries two kinds of reference, labelled separately:

- **Rule anchor**: an existing UK obligation that the control can support, such as PRIN, the Consumer Duty,
  SM&CR, SYSC or DISP. A rule anchor does not mean the rule requires this control.
- **Good practice**: practice the FCA has observed and published as illustrative examples, or an
  Opencomplai design choice. The FCA says its good-practice examples "do not create new requirements".

The FCA has said it does "not plan to introduce extra regulations for AI". No check on this page is an
FCA requirement unless the FCA says so in the source quoted. This page says "stop control" for the way an agent is
paused or stopped.

## Does it apply to you

The pack is meant for providers of AI agents, including vendors selling to UK regulated firms. A check only
assesses agents that are in its scope (for example UKA-05 only looks at agents marked `consumer_facing: true`).
When nothing is in scope, a check's row is left out of the report (and out of the per-agent findings), so it
never fails. Rule anchors describe obligations of the
*deployer* (the regulated firm) that a vendor's evidence can help it meet; they are not a vendor's own legal duty.
Whether the pack asks applicability questions under `framework_inputs.UK_AGENTIC` is to be confirmed.
<!-- TBD: applicability questions; Python Engineer -->

## How rows are decided

- Each check returns one row in the `UK_AGENTIC` framework report, with id `UK_AGENTIC:UKA-01` to
  `UK_AGENTIC:UKA-08`, and per-agent findings (`agent_findings`, each with its own `status` and `warning_codes`).
- The row takes the worst finding: Missing beats Partial with a warning, which beats Partial.
- **Partial is the best result.** A declaration in the manifest is not proof that the control works, so a row
  that passes reads **Partial ("declared, not verified")**, never Met.

The CLI table prints one label per check in a 5-wide label column: in 0.17.0 only FAIL, WARN, PASS, N/A, NOT EVALUATED
or ERROR. It never prints Met. **PASS means declared, not
verified**; that explanation is not printed. Mapping (branch `8d90a678`):

| CLI label | Engine status / run state | Meaning | Build effect |
|---|---|---|---|
| FAIL | Missing (fail-capable rows) | A fail condition is met | Exit 1 only under `--gate UK_AGENTIC`, and only for UKA-02 to UKA-05 |
| WARN | Partial + warning code | Declared with a weakness, or a warn-only check found a gap. A warn-only check never returns Missing: where its fail-class condition is met, the engine caps the row at Partial and puts the specific fail-class code in the `warning_codes` field: for UKA-01, `no_gate_no_limit` when `action_class` is set, or `unclassified_money_tool` on the keyword path (no `action_class`) (beta warn-only: UKA-01, 06, 07, 08) | Fails only for a fail-capable row (UKA-02 to UKA-05) under `--gate UK_AGENTIC --gate-fail-on partial`, which also lists it in JUnit/SARIF. A warn-only row never fails |
| PASS | Partial, no warning codes | Every condition is met on the declaration. PASS means declared, not verified | **Never fails a UK gate**, at any `--gate-fail-on` level (`missing`, `partial` and `unverified` included); never in `failed_controls`, JUnit or SARIF |
| ERROR | Unverified, `run_state: error` (the only `run_state` value in 0.17.0) | The check errored. The row stays in the report, with the rationale "The check hit an error; a gated row fails the gate." (fail-capable rows) or "The check hit an error. Warn-only row: it does not change the gate result." (warn-only rows) | Fail-capable row (UKA-02 to UKA-05): **always fails the gate**, whatever `--gate-fail-on` is, and appears in `failed_controls`, JUnit and SARIF. Warn-only row (UKA-01, 06, 07, 08): shown as ERROR in the CLI, JSON and dashboard, never in JUnit or SARIF, and does not change the exit code. Real capture (UKA-06 forced to error on the `after/` demo): `  UKA-06  ERROR Accountable owner [warn-only]`, exit `0` |
| NOT EVALUATED | — (row left out of the report rows and the gap report) | UKA-08 only, in two cases: (1) approval-gated tools but no agent decision log supplied (`--agent-log`): the JSON carries display "Not evaluated", reason "no agent decision log supplied"; (2) the decision-log chain is broken: reason "decision log chain broken; see UKA-02", and UKA-02 reports the failure (UKA-08 does not show ERROR) <!-- TBD: broken-chain NOT EVALUATED lands in the next tip after 28392465 (Compliance ruling); to confirm against capture. Python Engineer --> | Never fails |
| N/A | — (no row; listed in `not_applicable` with a reason) | Nothing in scope, for example "Not applicable: no consumer-facing agent". The report has no row for the check and lists it under `not_applicable`; the dashboard shows "Not in scope" | Never fails |
| — (never printed) | Met | Never returned by this pack | — |

A Missing result on a warn-only row is capped at Partial with its warning code, so it prints WARN.

- **Warn-only checks** (UKA-01, UKA-06, UKA-07, UKA-08 in the beta) never return Missing and never fail the gate, at
  any `--gate-fail-on` level. A warn-only row shows as WARN on every human-facing surface: the CLI table (marked
  `[warn-only]`), the JSON artifact's report rows (`status` with `warning_codes`) and the dashboard (which builds its
  `row_status` from those rows). JUnit and SARIF report gate failures only
  (rows in `failed_controls`, which in the beta means a failing UKA-02 to UKA-05), so warn-only rows never appear
  there. A Partial row with any warning is shown as WARN, never "PASS + WARN".
- Every heuristic (keyword lists, the 90-day window, the "single provider" rule, the mechanism allow-list) is
  marked `needs_founder_review: true` and `confidence: low`.
- The checks are pure: they read no clock (the run date is passed in) and no network. File references are
  checked as paths inside the repository.

| Check | Beta behaviour (working default D2) |
|---|---|
| UKA-01 | Warn-only in the beta (`fail_capable: false`; provisional). Rows are capped at Partial with the fail-class code in `warning_codes` (`no_gate_no_limit` when `action_class` is set; `unclassified_money_tool` on the keyword path), shown as WARN; never fails the gate |
| UKA-02 to UKA-05 | Fail-capable: can read Missing, and a Missing row fails `check` when the pack is gated |
| UKA-06 to UKA-08 | Warn-only: never Missing, never fails the build |

!!! note "Working default (D2, provisional)"
    Which checks can fail in the beta is decision D2, still Haytham's to confirm. This page follows the BRIEF working default:
    UKA-02 to UKA-05 fail only under `--gate UK_AGENTIC` (opt-in); **UKA-01, 06, 07, 08 are warn only**
    (provisional, coordinator default OQ-02, awaiting Haytham). This replaces the earlier working default in which
    UKA-01 to UKA-05 could fail. UKA-01 may be promoted later (F1, for classified money tools).

## Waivers (GA only)

UK waivers are planned for GA. In the beta, an `excluded` entry for a UK check
(`framework_inputs.UK_AGENTIC.excluded`) is rejected when the manifest loads, with exit 2 and the message
"UK_AGENTIC rows can't be excluded in the beta; UK waivers are planned for GA." To stop a check failing
the build, fix the declaration it reports.

## The checks

> **Wording source.** Objectives, conditions, finding and remediation wording below come from the UK Compliance
> Expert's draft check specification (27 Nov 2026, draft v0.2, for sign-off on Fri 4 Dec). **All finding and
> remediation wording is pending legal review.** Conditions marked *(proposed)* are the Compliance Expert's
> additions to the original plan and still need the Python Engineer's agreement and the 4 Dec sign-off.
> Citations the Compliance Expert could not verify are left out.

Real CLI output for the demo is under [Demo](#demo). The CLI prints one line per check: id, label, the check
name, `[warn-only]` where it applies, and the warning codes in brackets.

Shared definitions (all checks):

- **Side-effect tool:** `side_effects` is `true` or unset. Unknown counts as yes. `side_effects: false` takes a
  tool out of scope.
- **Side-effect agent:** an agent with at least one side-effect tool.
- **Evidence ref present:** a path to a file inside the repository. A ref that is a URL is accepted but not
  checked, and adds the warning `evidence_url_unchecked`. An empty evidence file (zero bytes or whitespace only) counts as present but adds the
  warning `evidence_empty` (UKA-02, 04, 05).
- **Keyword matching (heuristic, `confidence: low`):** only the tool **name** is used (never the free-text
  `scope`). It is split into whole tokens on non-alphanumerics and camelCase, including acronyms
  (`initiateACHTransfer` → `initiate`, `ach`, `transfer`), casefolded, and common inflections are normalised
  (`refunds` → `refund`). Whole tokens only, so `payroll` does not match `pay`.
- **Valid limit value** (pending legal review)**:** a number, or a string such as `"£250"`, `"1,000"`,
  `"100 GBP"`, `"GBP 100"`, `"GBP 1,000.50"` or `"1e3"`. A currency code and a symbol both before the number
  (`"GBP £100"`), or two currency markers (`"USD $5"`), is not accepted: it is not a limit, so a classified money
  tool with no approval gate then warns `no_gate_no_limit`. Above 0 and below 1e9 is valid. `0` counts as a limit (the tool is blocked) with the warning
  `limit_zero`; 1e9 or more counts with the warning `limit_implausible`. `${VAR}` is not a limit (warning
  `limit_unresolved`: declare the value). Booleans and negative numbers are not limits.

### UKA-01 · Approval gate or value limit for money and credit actions

**Fails when:** A tool that can move money or credit has no approval gate and no value or frequency limit declared (reported as a warning while warn-only; see the promotion note below).

**Beta:** warn-only (provisional default, OQ-02; Haytham to confirm). **Severity:** high. UKA-01 never fails
`--gate UK_AGENTIC` in the beta, at any `--gate-fail-on` level. Its fail-class condition (F1, no gate and no limit)
is reported as a warning until promotion: the row is capped at Partial and the code goes in `warning_codes`: `no_gate_no_limit` when `action_class` is set, `unclassified_money_tool` on the keyword path (no `action_class`). UKA-01 may be promoted later (F1 for classified money tools only, after
QA's false-positive re-run and Haytham's approval, at the earliest after the 11 Dec beta).

**What it checks.** Every agent tool that can move money, extend credit, trade or transfer value has a declared
human approval gate **or** a declared value or frequency limit.

**In scope (per tool, heuristic):**

- (a) `action_class` is `payment`, `credit`, `investment` or `transfer`; or
- (b) `action_class` is unset, the tool is a side-effect tool, and its name classifies as a money action.

How a name is classified *(proposed, QA-tuned)*: a name with no money keyword (`pay`, `payment`, `payout`,
`transfer`, `refund`, `charge`, `wallet`, `loan`, `credit`, `lend`, `borrow`, `trade`, `order`, `invest`, `buy`,
`sell`, `purchase`, `checkout`, `disburse`, `withdraw`, `deposit`, `remit`, `debit`, `topup`, `cashout`, `reorder`,
`rebalance`, `wire`, `money`, `funds`) is ignored. **Handoff tools are ignored**: `transfer_to_*`, `transfer_call`
and similar (first token `transfer`, second token such as `to`, `call`, `chat`, `agent`, `human`, with no
`funds`, `money` or `balance` token). A name that starts with a read-only verb (`get`, `list`, `view`, `search`,
`check`, `calculate`…), ends with a read-only noun (`history`, `status`, `summary`, `report`, `policy`…), or only has
a noisy money noun (`order`, `credit`, `wallet`, `trade`, `charge`, `loan`, `pay`) with no action verb, is read-only:
not in scope, with the warning `heuristic_match` ("Check this tool: heuristic match"). `heuristic_match` is emitted
only for a side-effect tool with no `action_class` whose name reads as read-only; a keyword money tool gets
`unclassified_money_tool` alone. Known misses include `executeSwap` and `release_escrow`.

**Applicable limit:** a key in the agent's `mandate.limits` with a valid limit value:

- **Money keys:** `max_value_per_action` and `max_value_per_day`. Amounts are compared as plain numbers and never
  converted. A currency symbol or code in a string value (`"£250"`, `"100 GBP"`) is accepted and ignored. A key
  named `currency` inside `mandate.limits` (in any case) is ignored: it is neither counted as a limit nor warned on. Keep all of an agent's limits in one
  currency.
- **Count key:** `max_actions_per_day`. If a count is the only limit, the warning is `count_limit_only`.
- **Per-tool keys:** `tool:<name>` or `<name>`, case-insensitive.
- **Other limit-like keys** (starting `max_` or `limit_`, or ending `_limit`, `_max` or `_cap`, such as
  `max_refund_gbp`) count as a limit, with the warning `limit_key_nonstandard` ("rename to a recognised key").

Per-day limits are declared only: they are not checked against the decision log.

**Inputs.** `tools[]`: `name`, `side_effects`, `requires_approval`, `action_class`; the agent's `mandate.limits`
and `mandate.prohibited_actions`.

| Label | Engine status | When |
|---|---|---|
| WARN (beta; fail-class) | Partial + `no_gate_no_limit` (never fails) | F1: classified in scope (a), `requires_approval` is not `true`, and no applicable limit. |
| WARN | Partial + `unclassified_money_tool` | F2: in scope only by name (no `action_class`). Classify the tool. Stays a warning after promotion. |
| WARN | Partial + warning | The tool is listed in `prohibited_actions` but still declared (`prohibited_but_declared`); the name reads as read-only (`heuristic_match`); `action_class` is `promotion` or `advice`, a possible regulated activity: see the checker UK track (`possible_regulated_activity`); the only limit is `max_actions_per_day`, a count, not a value (`count_limit_only`); or a limit warning above (`limit_zero`, `limit_implausible`, `limit_unresolved`, `limit_key_nonstandard`). |
| PASS | Partial | Classified in scope (a), approval required or an applicable limit, and no warning. |
| Not in scope *(no row)* | — | No in-scope tool. |

Limits are declared, not enforced: comparing them with the decision log is UKA-01b, planned after the beta.

**References (pending legal review).** Rule anchors describe the *deployer's* obligations that this evidence can
support, not a vendor's own legal duty.

- *Rule anchor:* Principle 2 (skill, care and diligence) and Principle 3 ("adequate risk management systems"),
  PRIN 2.1.1R; Consumer Duty, avoiding foreseeable harm (PRIN 2A.2.8R) and "appropriate friction" in customer
  journeys (PRIN 2A.6.2R(3)); SYSC 4.1.1R and SYSC 7.1.
- *Context: legislation (not a rule anchor; pending legal review).* Where the deployer is a payment service provider and the tool initiates payments (`action_class: payment` or `transfer`), the Payment Services Regulations 2017 may be relevant. Regulation 67(1) treats a payment transaction as authorised by the payer "only if the payer has given its consent", and regulation 67(2)(b) says consent "must be given in the form, and in accordance with the procedure, agreed between the payer and its payment service provider". Regulation 100(1) says a payment service provider "must apply strong customer authentication where a payment service user … initiates an electronic payment transaction". These are the payment service provider's obligations. How they apply when an AI agent initiates or instructs a payment is a question for legal review. UKA-01 does not test consent or strong customer authentication, and a passing result says nothing about either. The FCA asks firms to "consider whether it is appropriate to accept payments instructed by an AI agent" (*Our approach to Agentic AI*, 24 Nov 2026).
  <!-- Shown only for tools with action_class payment or transfer (not credit/investment); never in finding/remediation text, CLI, SARIF or JUnit output. Sources: legislation.gov.uk regs 67 and 100, read 27 Nov 2026 by the Compliance Expert; re-check at the 4 Dec freeze. Delete if counsel's answer to LQ-07 says so. -->
- *FCA agentic AI page (24 Nov 2026):* AI "moving beyond providing information to initiating transactions, moving
  money, arranging borrowing or making investment decisions"; firms should "consider whether it is appropriate to
  accept payments instructed by an AI agent".
- *DRCF (30 Oct 2026):* "how authority to act is given".
- *Good practice (FCA, 19–20 Oct 2026):* "set clear thresholds for when human intervention and escalation were
  needed".

**Finding (pending legal review).** "Agent `{agent}` can run `{tool}`, which can move money or credit, with no
human approval step and no value or frequency limit declared. The FCA says it expects regulated firms to
'demonstrate that you understand … the controls necessary to manage those risks in real time and in stress
situations' (*Our approach to Agentic AI*, 24 Nov 2026). This is a gap in declared controls, not a legal finding." / "Tool `{tool}` looks like a money or credit action (`{matched_token}`)
but has no `action_class`. Classify it so the right controls can be checked. If it cannot move value, set
`side_effects: false` or `action_class: other`." / "`{tool}` has a count limit but no value limit. A count caps how
many actions run, not how much money moves. Consider a value limit or an approval step."

**Remediation (pending legal review).** "Add `requires_approval: true` to `{tool}`, **or** add a limit under
`mandate.limits` (for example `max_value_per_action: 250`, or `tool:{tool}: 250`). Set `action_class` (`payment`,
`credit`, `investment`, `transfer` or `other`). Setting `action_class: other` takes the tool out of scope, so use
it only if the tool cannot move value. A declaration is recorded as *declared, not verified*. Runtime limit checks
against your decision log are planned."

```json
{ "name": "refund_customer", "kind": "function", "side_effects": true,
  "action_class": "payment", "requires_approval": true }
```

**Example (real output, demo `before/`, CLI 0.17.0).**

```text
  UKA-01  WARN  Approval gate or value limit for money and credit actions [warn-only] (unclassified_money_tool)
```
<!-- Real capture: pe-handoff/uk-agentic-samples (feat/uk-agentic-pack 28392465, captured at 01cb2e3f, 0.17.0 wheels) -->

### UKA-02 · Agent action logging

**Fails when:** Agent actions are not logged: a side-effect agent has no decision log in the repository, or a supplied log fails its hash-chain or mandate check.

**Beta:** fail-capable. **Severity:** high.

**What it checks.** Every side-effect agent writes a decision log that exists in the repository and, when a log is
supplied, verifies (hash chain and recomputed mandate check). In 0.17.0 `check` verifies the hash chain only;
signatures are checked with `opencomplai verify`, not `check`.

**Inputs.** `logging.decision_log_ref`; the referenced file; the decision log when supplied: an explicit
`--agent-log <path>`, or the default `agent-log.jsonl` if it exists.

| Label | Engine status | When (per side-effect agent) |
|---|---|---|
| FAIL | Missing | No `logging`, or `decision_log_ref` missing or blank. |
| FAIL | Missing | The ref names no regular file inside the repository, or its `#anchor` is not found. |
| FAIL | Missing | With a log: the hash chain is broken. |
| FAIL | Missing | With a log: one or more actions fall outside the declared mandate (recomputed; the log's own flag is not trusted). |
| WARN | Partial + warning | A supplied log has no entries for this agent (`log_no_entries`); `captures_intent` is not `true` (`intent_not_captured`); the ref is a URL (`evidence_url_unchecked`); the log file is empty (`evidence_empty`). |
| PASS | Partial | The ref resolves and, with a log, the chain is intact with no out-of-mandate entries. |
| *(no row)* | — | No side-effect agent. |

A hash chain cannot show that the newest entries were removed unless an expected head or count is supplied.

**References (pending legal review).** No UK rule requires an agent decision log as such; the link is evidential
(records, complaints, monitoring).

- *Good practice (FCA):* "Logging and audit trails of AI interactions"; "Firms kept records of consumer prompts,
  outputs, model versions, applied filters and escalation decisions."
- *Rule anchor:* SYSC 9.1 record-keeping (for MiFID business, SYSC 9.1.2-AR); DISP 1.3.1R and DISP 1.3.3R
  (complaints handling and root-cause analysis), with the AI Update §3.46 noting complaints "about AI decisions";
  Consumer Duty monitoring (PRIN 2A.9) and redress (PRIN 2A.2.5R); SYSC 4.1.1R.
- *DRCF:* "who is accountable for the agent's decisions and how to obtain redress when something goes wrong".

**Finding (pending legal review).** "Agent `{agent}` can take actions, but no decision log was found at `{ref}`.
Without a record of what the agent did and why, outcomes are hard to monitor and complaints hard to investigate."
With a log: "The decision log for `{agent}` did not verify: `{reason}`." / "`{n}` logged actions fall outside the
agent's declared mandate (first: seq `{seq}`, tool `{tool}`)."

**Remediation (pending legal review).** "Declare `logging.decision_log_ref` pointing to the log file (or its
schema) in this repository, and write one entry per tool call (the OpenComplAI SDK `AgentDecisionLog` does this,
hash-chained and optionally signed). Run `opencomplai check --agent-log <path>` in CI to verify it. Investigate any
out-of-mandate entries before release."

If the log lives with your customer, commit its schema or a fixture and point the ref at it.

### UKA-03 · Agent inventory and mandates

**Fails when:** The inventory is incomplete or a mandate is stale: an undeclared agent framework or MCP server, an inventory error, an expired mandate, or a side-effect agent with no mandate.

**Beta:** fail-capable. **Severity:** high (every other check depends on it).

**What it checks.** The agent inventory matches what the scanner sees, is internally consistent, and every
side-effect agent has a current mandate. The scanner looks for langgraph, openai-agents, pydantic-ai, smolagents,
google-adk, @mastra/core, crewai, autogen and MCP servers.

**Inputs.** `agent_inventory`; the scan of the same repository; mandates (`granted_by`, `expires_at`,
`review_cadence`).

**Needs a scan.** Without one, UKA-03 cannot look for undeclared frameworks, MCP servers or providers and adds
the warning `scan_not_run`: the row prints WARN. That happens when `check` runs without `--scan`, and when `gaps` or
`agents report --profile uk` runs without `--scan-report`.

| Label | Engine status | When |
|---|---|---|
| FAIL | Missing | The inventory has errors (dangling parent or delegate, unknown tool reference, delegation too deep). |
| FAIL | Missing | The scan finds an agent framework or MCP server that is not declared. Found only under `examples/`, `example/`, `samples/`, `sample/`, `demo/` or `demos/`, it is a warning instead (`undeclared_in_sample_path`); found only under `tests/` or `test/`, it is dropped. |
| FAIL | Missing | A mandate has expired. |
| FAIL | Missing | A side-effect agent has no mandate. |
| WARN | Partial + warning | A mandate expires within 30 days (`mandate_expiring`); no `review_cadence` (`no_review_cadence`); the scan finds an undeclared model provider (`provider_undeclared`); no scan result reached the check, so undeclared frameworks, MCP servers and providers were not looked for (`scan_not_run`); an undeclared agent found only in sample code (`undeclared_in_sample_path`). |
| PASS | Partial | None of the above. |
| *(no row)* | — | No agent framework detected and no agents declared. |

**References (pending legal review).**

- *Good practice (FCA §3.5):* firms "registered their agents in a central inventory … which agents are live, who
  owns them, what systems and data they can access, and what controls apply". Illustrative, not a rule.
- *FCA agentic AI page:* the FCA expects regulated firms to "demonstrate that you understand the systems you use,
  the degree of autonomy those systems have…".
- *Rule anchor:* Principle 3 (PRIN 2.1.1R); SYSC 4.1.1R; SYSC 15A.4.1R mapping, only where SYSC 15A applies and
  the agent supports an important business service; SYSC 8.1.8R(5) (rule for common platform firms; guidance for others) supervising outsourced
  functions.
- *DRCF:* "how authority to act is given".

**Finding (pending legal review).** "The scan found `{detected}` in this repository, but no matching agent is
declared in the inventory." / "The mandate for `{agent}` expired on `{expires_at}`." / "`{agent}` can take actions
but has no mandate saying what it is allowed to do."

**Remediation (pending legal review).** "Declare every agent and MCP server in `agent_inventory`, with its tools and
a mandate (`permitted_actions`, `prohibited_actions`, `limits`, `granted_by`, `expires_at`, `review_cadence`).
Renew or re-approve expired mandates."

Vendored, example or test code that imports an agent framework can trigger a false positive; use the scan's
existing excludes.

### UKA-04 · Stop control

**Fails when:** No stop control is declared (or the mechanism isn't allowed, or its evidence is missing) for an autonomous or side-effect agent.

**Beta:** fail-capable. **Severity:** high.

**What it checks.** Every autonomous or side-effect agent has a declared, evidenced and recently tested way to
pause or stop it.

**In scope:** agents with `autonomy: autonomous`, or side-effect agents.

**Inputs.** `autonomy`; `stop_control` (`mechanism`, `evidence_ref` as a repository path, `last_tested` as a date).

| Label | Engine status | When |
|---|---|---|
| FAIL | Missing | No `stop_control`. |
| FAIL | Missing | `mechanism` is not one of `halt_state`, `feature_flag`, `credential_revocation`, `sdk_pause`, `platform_control` (allow-list, heuristic). |
| FAIL | Missing | `evidence_ref` missing or not in the repository. |
| WARN | Partial + warning | `last_tested` missing, in the future, or more than 90 days before the run date (heuristic; `stop_control_untested`); the evidence is a URL (`evidence_url_unchecked`); the evidence file is empty (`evidence_empty`). |
| PASS | Partial | Allowed mechanism, evidence present, tested within 90 days. |
| *(no row)* | — | No in-scope agent. |

`halt_state` is Opencomplai's halt, approve and resume flow ([approve / resume](../cli/approve-resume.md)). A
platform-level stop, such as your customer's API gateway, counts: use `platform_control` with a runbook in the
repository. <!-- TBD: confirm sdk_pause is accepted in 0.17.0 although the SDK pause is post-beta. Python Engineer -->

**References (pending legal review).**

- *FCA agentic AI page:* "We expect you to demonstrate that you understand … the controls necessary to manage those
  risks in real time and in stress situations" (addressed to regulated firms).
- *Good practice (FCA):* an incident playbook with thresholds informing "enhanced monitoring or temporary shutdown"
  (Case study M); use cases "limited, strengthened or stopped" (§3.5).
- *Rule anchor:* Principle 3 (PRIN 2.1.1R). Where SYSC 15A applies and the agent supports an important business
  service: SYSC 15A.2.9R (remaining within impact tolerance) and SYSC 15A.5.3R (scenario testing), with the AI
  Update §3.14. SYSC 4.1.6R and 4.1.7R (business continuity; rules for common platform firms).

**Finding (pending legal review).** "Agent `{agent}` can act `{autonomously | with side effects}`, but no stop or
pause control is declared. The FCA says it expects regulated firms to understand 'the controls necessary to manage
those risks in real time and in stress situations'."

**Remediation (pending legal review).** "Declare `stop_control: {mechanism, evidence_ref, last_tested}`. Use
`halt_state` if you run the OpenComplAI halt/approve/resume flow, or point to your feature flag, credential
revocation or platform control. Test it and record the date."

```json
"stop_control": { "mechanism": "feature_flag",
                  "evidence_ref": "docs/runbooks/stop-refund-agent.md",
                  "last_tested": "2026-11-20" }
```

### UKA-05 · AI disclosure for consumer-facing agents

**Fails when:** AI disclosures are missing for a consumer-facing agent: no AI-interaction or limits-of-advice disclosure, or no evidence of it in the repository.

**Beta:** fail-capable. **Severity:** high.

**What it checks.** A consumer-facing agent tells people they are dealing with AI and explains the limits of its
financial information or advice, backed by real copy or middleware in the repository, and where possible offers a
route to a person.

**In scope:** agents with `consumer_facing: true`.

**Inputs.** `consumer_facing`; `disclosures` (`ai_interaction`, `limits_of_advice`, `human_route`,
`evidence_ref`); the evidence file; the existing EU AI Act Art. 50 transparency middleware pattern.

| Label | Engine status | When |
|---|---|---|
| FAIL | Missing | No `disclosures`; `ai_interaction` not `true`; or `limits_of_advice` not `true`. |
| FAIL | Missing | `evidence_ref` missing or not in the repository, **and** no Art. 50 transparency middleware file is found. |
| WARN | Partial + warning | `human_route` not `true` (`human_route_missing`); `consumer_facing` unset on an agent with an `advice`, `information`, `promotion`, `payment` or `credit` tool (`consumer_facing_unset`); the evidence is a URL (`evidence_url_unchecked`); the evidence file is empty (`evidence_empty`). |
| PASS | Partial | All of the above met. |
| *(no row)* | — | No agent has `consumer_facing: true`, and no unset-flag warning. |

An empty evidence file never satisfies the Art. 50 fallback: it needs a non-empty file that is not a TODO
placeholder (pending legal review).

**A disclosure alone is not enough.** The FCA pairs disclaimers with "effective operational safeguards", so UKA-05
is read together with UKA-01 and UKA-04. The check looks for one **specific** AI and limits notice; it does not
reward more boilerplate.

**References (pending legal review).**

- *FCA agentic AI page:* "We expect AI providers to help consumers understand the limits of financial information
  and advice generated by their models through clear, proportionate and consistent disclaimers and also bolster
  these with effective operational safeguards."
- *Rule anchor:* the consumer understanding outcome, PRIN 2A.5.3R; good faith, PRIN 2A.2.1R; consumer support,
  PRIN 2A.6.2R (linked to `human_route`); Principle 7 (PRIN 2.1.1R) where the Consumer Duty does not apply.
- *Good practice (FCA §2.2–2.3):* explain "what it could and could not do; when the consumer should look for help
  from another source"; let consumers "choose between AI-enabled or non-AI support".
- *DRCF:* "how consumers can understand when and how an agent acts on their behalf".

**Finding (pending legal review).** "Agent `{agent}` talks to consumers, but no `{AI-interaction |
limits-of-advice}` disclosure was found. Consumers should be able to tell they are dealing with AI and what its
financial information can and cannot be relied on for."

**Remediation (pending legal review).** "Show a short, specific notice where the conversation starts (that this is
an AI assistant, what it can and cannot help with, and how to reach a person), and declare `disclosures:
{ai_interaction: true, limits_of_advice: true, human_route: true, evidence_ref: <file>}`. OpenComplAI's
transparency middleware template can be used as a starting point. Keep it proportionate: one clear notice is better
than repeated boilerplate. Final consumer wording is the deployer's responsibility."

B2B or staff-only assistants should set `consumer_facing: false`.

### UKA-06 · Accountable owner

**Fails when:** No accountable owner is declared (warn only: reported as a warning, never fails the build).

**Beta:** warn-only; never fails the gate. **Severity:** medium. A vendor cannot name its customer's senior manager.

**What it checks.** Each agent names the **roles** (not people) that own it on the business and technical side, and
leaves a slot for the deployer's accountable senior manager.

| Label | Engine status | When (per agent) |
|---|---|---|
| WARN | Partial + warning | `business_owner_role` missing or blank (`business_owner_missing`); `technical_owner_role` missing or blank (`technical_owner_missing`); `deployer_accountable_role` unset, "for your deployer to fill: the senior manager accountable for this agent" (`deployer_role_unset`); `deployer_accountable_role` is set in the vendor's manifest, "Deployer role set by the vendor" (`deployer_role_vendor_set`; pending legal review); a value looks like a personal name or an email address (heuristic; `role_looks_personal`). |
| PASS | Partial | All three roles declared. |
| *(no row)* | — | No agents. |

Role strings stay in your manifest and are not sent to the dashboard.

**References (pending legal review).** There is no FCA prescribed responsibility for AI under SM&CR, so this page
says "the senior manager accountable for this agent".

- *FCA agentic AI page:* "Senior managers are responsible for any AI models deployed within the area of the
  business they are responsible for, whether these are developed in house or by a third party."
- *Rule anchor (SM&CR firms):* Senior Manager Conduct Rules SC1 and SC3 (COCON 2.2); the management
  responsibilities map (SYSC 25); overall responsibility (SYSC 26); and, where the firm has one, the chief operations
  function (SMF24, SUP 10C.6B.2R) as a possible owner. Not every firm has an SMF24, and the FCA does not prescribe
  an AI owner (SYSC 24.2.6R).
- *Good practice (FCA Case study L):* "Ultimate accountability sat with the SMF responsible for the business area…
  A separate model owner oversaw the technical build."

**Finding → remediation (pending legal review).** "No `{business | technical}` owner role is declared for
`{agent}`." → "Add `accountability.business_owner_role` and `technical_owner_role` as role titles (for example
'Head of Payments Ops'), not personal names. Leave `deployer_accountable_role` for your customer to complete."

### UKA-07 · Model provider fallback

**Fails when:** A single model provider has no fallback (warn only: reported as a warning, never fails the build).

**Beta:** warn-only; never fails the gate. **Severity:** medium.

**What it checks.** Side-effect agents declare what happens if their model provider is unavailable or retires the
model.

**Inputs.** `models[]` (`provider`, `model`, `via`, `fallback`) of side-effect agents.

| Label | Engine status | When |
|---|---|---|
| WARN | Partial + warning | A side-effect agent has no model with a `fallback` (`no_fallback`); every side-effect agent's primary models share one provider and no fallback anywhere names a different provider (inventory level; `single_provider`). |
| PASS | Partial | Each side-effect agent has a fallback, and neither warning applies (see the known beta limitation below). |
| *(no row)* | — | No side-effect agent. |

The same provider through two hosts (recorded in `via`) counts as one provider.

!!! warning "Known beta limitation (pending legal review)"
    If an agent's fallback model comes from the same provider as its primary model, the beta does not warn about
    it. The inventory-level `single_provider` warning still applies. A same-provider fallback helps if a model is
    retired, but not if the provider is unavailable.
    Provider names are matched through an alias map: `azure-openai` counts as `openai`; `aws-bedrock`, `bedrock` or
    `vertex` with a `claude*` model counts as `anthropic`; `vertex` with a `gemini*` model counts as `google`.
`fallback` is `{provider, model, via?}`, optional, the same shape as the primary model reference (provisional until the
code lands).

**References (pending legal review).**

- *Good practice (FCA §4.2):* "Reducing single-vendor dependence"; "build in visibility of model changes, fallback
  plans and exit options"; Case study T.
- *Rule anchor:* SYSC 8.1.1R; SYSC 8.1.8R(11) and (12) (rules for common platform firms; guidance for others);
  where SYSC 15A applies, SYSC 15A.4.1R and the SYSC 15A.5 scenario "unavailability of third party services"; the
  AI Update §3.15.
- *FCA agentic AI page:* "operational resilience of their platforms and their commercial partners".

**Finding → remediation (pending legal review).** "All action-taking agents depend on `{provider}` and no fallback
is declared." → "Declare `fallback: {provider, model}` for each model, and document how the agent degrades safely
(for example: stop taking actions and hand over to a person) if no model is available."

### UKA-08 · Approval references for approval-gated tools

**Fails when:** Human approval is not evidenced: an approval-gated tool ran with no approval reference recorded (warn only in beta: reported as a warning, never fails the build).

**Beta:** warn-only; never fails the gate. **Severity:** medium. Not fail-capable at GA either unless `approval_ref`
can be cross-checked against an approval record.

**No approval-gated tool:** the CLI prints `N/A` ("Not applicable: no approval-gated tool"; dashboard: "Not in
scope"). This is the demo's `before/`. **Approval-gated tools but no decision log (`--agent-log`):** the row is left
out of the report rows and the gap report, the CLI prints `NOT EVALUATED`, and the JSON carries display "Not
evaluated" with reason "no agent decision log supplied". It never fails. **Broken decision-log chain:** UKA-08 also
prints `NOT EVALUATED`, not `ERROR`, with reason "decision log chain broken; see UKA-02"; UKA-02 reports the broken
chain. It never fails. <!-- TBD: broken-chain NOT EVALUATED lands in the next tip after 28392465 (Compliance ruling); to confirm against capture. Python Engineer -->

| Label | Engine status | When |
|---|---|---|
| WARN | Partial + warning | A decision-log entry for an approval-gated tool has outcome `success` and no non-empty `approval_ref` (`approval_not_evidenced`). |
| PASS | Partial | Every such entry has a non-empty `approval_ref`. This shows that a reference was recorded, not that a human reviewed the action. |
| NOT EVALUATED | — (row left out) | Approval-gated tools, but no decision log supplied; or the decision-log chain is broken (reason "decision log chain broken; see UKA-02"; lands in next tip, to confirm against capture). |
| N/A | — (no row; `not_applicable`) | No approval-gated tool. |

**Only `approval_ref` counts** (provisional until the code lands): an optional field on SDK decision-log entries
(SDK 0.17.0 or later) holding an opaque id of the approval record, such as a ticket or approval-token id.
**`approval_ref` must not hold names or emails.** `mandate_ref` records authority to act and never counts. The
oversight log is **not** used: its entries are per-system build approvals, and matching them to tool calls would
claim a per-action human approval that never happened. Until your SDK writes `approval_ref`, every gated success
warns.

**References (pending legal review).**

- *Good practice (FCA §3.3, smaller firms):* "record whether staff needed to review AI outputs, whether this
  happened, and whether they approved the outputs, overrode them or escalated issues … rather than relying on an
  assumed control"; avoid a "'box-ticking' exercise" (Case study O).
- *Rule anchor:* COCON 2.2 SC1 (reasonable steps); SYSC 4.1.1R; PRIN 2A.8 (customer outcomes as a "central focus"
  of risk controls).

**Finding → remediation (pending legal review).** "`{n}` actions by `{tool}` (approval required) ran with no
recorded human approval (first: seq `{seq}`)." → "Record the approval reference on each approved action: pass
`approval_ref` (a ticket or approval-token id, never a name or email) to `AgentDecisionLog.record(...)` (SDK ≥
0.17.0)."

## Warning codes (0.17.0)

Every beta `warning_codes` value comes from a closed list of 30 codes for 0.17.0, all listed below. A warn-only check's fail-class code (for UKA-01, `no_gate_no_limit` or `unclassified_money_tool`)
is reported in `warning_codes` on a Partial row. Short labels and detail text are the Compliance Expert's copy,
**pending legal review**.

`heuristic_match` is also the tag on heuristic results; where it appears as a tag, only its short label is shown
("Check this tool: heuristic match").

| # | Code | Check | Short label | Detail (pending legal review) |
|---|---|---|---|---|
| 1 | `mandate_expiring` | UKA-03 | Mandate expires within 30 days | This agent's mandate expires within 30 days; renew or re-approve it, because an expired mandate is reported as Missing on UKA-03 and blocks the build when the UK gate is on (the 30-day window is our heuristic). |
| 2 | `stop_control_untested` | UKA-04 | Stop control not recently tested | A stop control is declared, but its last test date is missing, in the future or more than 90 days old, so consider testing it and recording the date (the 90-day window is our heuristic; the FCA sets no test frequency). |
| 3 | `no_review_cadence` | UKA-03 | Mandate has no review schedule | This agent's mandate doesn't say how often it is reviewed (`review_cadence`); adding one supports your deployer's oversight of what the agent is allowed to do. |
| 4 | `human_route_missing` | UKA-05 | No route to a person declared | This consumer-facing agent doesn't declare a way for people to reach a human (`human_route`); offering one supports your deployer's consumer-support obligations. |
| 5 | `heuristic_match` | UKA-01 (also a tag on heuristic results) | Check this tool: heuristic match | Our keyword heuristic matched this tool's name, but the name looks read-only, so it wasn't treated as a money tool; set `action_class` (or `side_effects: false` if it can't move value) so the right checks apply. |
| 6 | `business_owner_missing` | UKA-06 | No business owner role | No business owner role is declared for this agent; add a role title (for example 'Head of Payments Operations'), not a person's name. |
| 7 | `technical_owner_missing` | UKA-06 | No technical owner role | No technical owner role is declared for this agent; add a role title (for example 'Lead ML Engineer'), not a person's name. |
| 8 | `deployer_role_unset` | UKA-06 | For your deployer to fill | For your deployer to fill: the senior manager accountable for this agent; leave it blank in a vendor manifest and ask your customer to complete it. |
| 9 | `deployer_role_vendor_set` | UKA-06 | Deployer role set by the vendor | A deployer accountable role is set in your manifest, but your deployer decides who is accountable, so confirm it with them. |
| 10 | `single_provider` | UKA-07 | All agents rely on one provider | Every action-taking agent uses the same model provider and no fallback uses another one, so an outage at that provider would affect them all; a fallback from a different provider supports your deployer's resilience planning. |
| 11 | `no_fallback` | UKA-07 | No fallback model | This action-taking agent declares no fallback model; declaring one, and how the agent stops safely if no model is available, supports your deployer's resilience planning. |
| 12 | `approval_not_evidenced` | UKA-08 | Approval reference not recorded | An approval-gated tool ran with no approval reference recorded in the decision log; pass `approval_ref` (a ticket or approval-token id, never a name or email) for each approved action, noting that a recorded reference does not show that a person reviewed it. |
| 13 | `provider_undeclared` | UKA-03 | Model provider not declared | The scan found a model provider in this repository that no agent declares under `models`; declare it if an agent uses it (it may be used for a non-agent feature). |
| 14 | `count_limit_only` | UKA-01 | Count limit only, no value limit | The only limit caps how many actions run, not how much money moves, so consider a value limit or an approval step. |
| 15 | `evidence_empty` | UKA-02, 04, 05 | Evidence file is empty | The evidence file exists but is empty, so it was counted as declared but shows nothing; point to a file with real content. |
| 16 | `limit_key_nonstandard` | UKA-01 | Limit name not recognised | This limit looks like a real limit (for example `max_refund_gbp`) and was counted, but rename it to `max_value_per_action`, `max_value_per_day`, `max_actions_per_day` or `tool:<name>` so it's read reliably. |
| 17 | `consumer_facing_unset` | UKA-05 | Consumer-facing not declared | This agent's tools suggest it may deal with consumers, but `consumer_facing` isn't set, so disclosure checks were skipped; set it to `true` or `false`. |
| 18 | `no_gate_no_limit` | UKA-01 | Money tool with no approval gate and no limit | A tool classified as a money or credit tool (payment, credit, investment or transfer) has no approval gate and no value or frequency limit declared; in the beta this is a warning and doesn't fail the build. |
| 19 | `unclassified_money_tool` | UKA-01 | Classify this tool: matched by keyword | A tool name matched our money keywords and has no `action_class`, so set `action_class`, or `side_effects: false` if it can't move value (this match is a heuristic). |
| 20 | `limit_zero` | UKA-01 | Limit set to 0 | A limit of 0 is declared, so this tool can't run; if it should run, set a real value limit or an approval step. |
| 21 | `evidence_url_unchecked` | UKA-02, 04, 05 | Evidence is a link, not checked | The evidence is a URL. OpenComplAI accepted it but did not open or check it. Point to a file in this repository to have it checked. |
| 22 | `scan_not_run` | UKA-03 | Inventory not compared with a scan | No scan result reached this check, so undeclared agent frameworks and MCP servers were not looked for. Run `opencomplai check --scan`, or pass `--scan-report` to `gaps` or `agents report --profile uk`. |
| 23 | `possible_regulated_activity` | UKA-01 | May be a regulated activity: check | This tool is classed as `{advice \| promotion}`. Depending on what it does, that may be a regulated activity. Use the assessment checker's UK questions and ask your adviser. This is not a legal finding. |
| 24 | `limit_unresolved` | UKA-01 | Limit is an unresolved reference | The limit is a variable reference (`${...}`), so its value isn't known and it doesn't count as a limit. Declare the actual value. |
| 25 | `limit_implausible` | UKA-01 | Limit looks too high to restrict anything | The declared limit is 1,000,000,000 or more (or infinite), so it may not restrict anything. Check the value. |
| 26 | `prohibited_but_declared` | UKA-01 | Tool is both prohibited and available | This tool is listed in the mandate's prohibited actions but is still declared for the agent. Remove the tool, or correct the mandate. |
| 27 | `log_no_entries` | UKA-02 | Decision log has no entries for this agent | A decision log was supplied, but it has no entries for this agent. Check that the agent writes to it. |
| 28 | `intent_not_captured` | UKA-02 | Log doesn't record why the agent acted | The decision log isn't declared as capturing intent (`captures_intent` isn't `true`). Recording why each action was taken helps you investigate outcomes and complaints. |
| 29 | `role_looks_personal` | UKA-06 | Owner looks like a person's name or email | Owner fields should hold role titles, not personal names or email addresses. Use a role such as 'Head of Payments Operations'. |
| 30 | `undeclared_in_sample_path` | UKA-03 | Undeclared agent found only in example or sample code | An agent framework or MCP server was found only in example, sample or demo folders, and it isn't declared. If that code ships, declare the agent; if it doesn't, this warning can be ignored. |

`mechanism_not_allowed` (UKA-04) is a fail code, not a warning code. Some further warnings are planned for GA and are
not emitted in 0.17.0.
<!-- Copy source: compliance/open-questions.md §1A (27 Nov 13:58). The vendor-entered deployer role value is never shown as the deployer's recorded accountable role. -->

## Gate the build: `--gate UK_AGENTIC`

`UK_AGENTIC` uses the existing framework gate of [`check`](../cli/check.md); there is no new mechanism. Without
a gate, UKA rows are reported and never change the exit code.

### Usage

```bash
opencomplai check --gate UK_AGENTIC
```

or in `opencomplai.yaml` at the repository root:

```yaml
# Gate example for UK_AGENTIC.
# A UK_AGENTIC row that is Missing fails `opencomplai check` with exit 1.
gate:
  frameworks: [UK_AGENTIC]
  fail_on: missing
```

!!! note "`--gate UK_AGENTIC` adds the target (provisional until the code lands)"
    In 0.17.0, `--gate UK_AGENTIC` adds `UK_AGENTIC` to the run's targets automatically, so you do not need
    `compliance_targets` or `--target`. Gates on other frameworks are unchanged: they still have to be targets.

| Flag | Meaning |
|---|---|
| `--gate UK_AGENTIC` | Gate on the pack. Repeatable with other keys. Replaces `gate.frameworks` from `opencomplai.yaml`. |
| `--gate-fail-on missing` | Default, and the recommended setting for `UK_AGENTIC`. A Missing (FAIL) row and an errored fail-capable row fail. A PASS row never fails. |
| `--gate-fail-on partial` | Also fails fail-capable rows (UKA-02 to UKA-05) shown as WARN (Partial with warnings), and lists them in JUnit/SARIF. A row shown as PASS never fails at any level, and warn-only rows (UKA-01, 06, 07, 08) never fail. Stricter than needed for most teams: **keep `missing` (recommended)**. |
| `--gate-fail-on unverified` | For `UK_AGENTIC`, the same rule as `partial`: only fail-capable rows (UKA-02 to UKA-05) shown as WARN fail, plus Missing and errored fail-capable rows. A row shown as PASS (declared, not verified) never fails, and warn-only rows never fail. |
| `--agent-log <path>` | Decision log for UKA-02 and UKA-08. Without the flag, `agent-log.jsonl` is used if it exists. |

### Exit codes

`UK_AGENTIC` adds no exit code. It uses the contractual codes in [Exit codes](../cli/exit-codes.md):

| Code | Constant | With `UK_AGENTIC` |
|---:|---|---|
| `0` | `PASS` | No fail-capable gated UKA row is Missing, and nothing else failed. |
| `1` | `CONTROL_FAIL` | A gated, fail-capable UKA row is Missing (beta: UKA-02 to UKA-05; warn-only rows never read Missing), or another control failed. |
| `2` | `VALIDATION_FAIL` | Bad manifest (including new fields a CLI older than 0.17.0 does not know), or a bad `gate` setting. |
| `3`, `4` | `POLICY_BLOCK`, `TRAP_DETECTED` | EU AI Act only. A gated framework never produces `3` or `4` and never halts the system. |

### CI example (GitHub Actions)

```yaml
- uses: Opencomplai/opencomplai-action@<40-hex commit SHA> # v1
  with:
    manifest: system-manifest.json
    args: --with-gaps --gate UK_AGENTIC --gate-fail-on missing --report-junit report.xml
```

No `--target` is needed: the gate adds `UK_AGENTIC` as a target (provisional until the code lands).
<!-- TBD: confirm the action's bundled CLI version picks up 0.17.0. Python Engineer -->

JUnit and SARIF carry one entry per failed UKA row, as for every gated framework.

### Demo

Provisional (D3): open-source path. `examples/uk-agentic-demo/` has `before/` and `after/` folders.
In `before/`, an agent's `refund_customer` tool has no `action_class`, no approval flag and no limit. UKA-01
shows a warning. UKA-01 is warn-only in the beta, and every other UKA check is satisfied or not applicable, so the
gate passes with the warning. `after/` adds only `action_class: payment` and `requires_approval: true` (no limit;
the approval gate alone is enough): the warning clears and the row reads PASS (PASS means declared, not verified).

```bash
opencomplai check --gate UK_AGENTIC --scan --with-gaps
```

`before/` (exit `0`):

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

`after/` (exit `0`) is identical except for two lines:

```text
  UKA-01  PASS  Approval gate or value limit for money and credit actions [warn-only]
  UKA-08  PASS  Approval references for approval-gated tools [warn-only]
```
<!-- Real capture: pe-handoff/uk-agentic-samples (feat/uk-agentic-pack 28392465, captured at 01cb2e3f, 0.17.0 wheels) -->

UKA-05 is N/A because the demo agent is not consumer-facing. UKA-08 is N/A in `before/` because no tool requires
approval yet; in `after/` the approval-gated tool's logged actions carry an approval reference. Output from the
0.17.0 build of `feat/uk-agentic-pack` (`28392465`). The pushed scan JSON reports UKA-01 in `before/` as:

```json
{
  "article": "UK_AGENTIC:UKA-01",
  "status": "partial",
  "evidence_class": "hybrid",
  "warning_codes": ["unclassified_money_tool"],
  "agent_findings": [
    { "agent_id": "support-agent", "status": "partial", "warning_codes": ["unclassified_money_tool"] }
  ]
}
```

and lists N/A checks with a reason under `not_applicable`, for example
`"UK_AGENTIC:UKA-05": "Not applicable: no consumer-facing agent"`. Artifacts carry `"schema_version": "1.1"` and,
in the captured build, `"cli_version": "0.17.0"`.
<!-- JSON trimmed (fields omitted, values unchanged) from pe-handoff/uk-agentic-samples/uk-pushed-scan-sample.json (28392465) -->

JUnit and SARIF carry pack rows only when they fail the gate, so neither demo run adds UKA rows there.

**A gate failure (exit `1`).** The same demo without its `stop_control` (the `before/` manifest minus `stop_control`)
fails the gate on UKA-04:

```text
UK_AGENTIC (beta) gate: failed (fail_on missing)
  UKA-01  WARN  Approval gate or value limit for money and credit actions [warn-only] (unclassified_money_tool)
  UKA-02  PASS  Agent action logging
  UKA-03  PASS  Agent inventory and mandates
  UKA-04  FAIL  Stop control (no_stop_control)
  UKA-05  N/A   AI disclosure for consumer-facing agents
  UKA-06  PASS  Accountable owner [warn-only]
  UKA-07  PASS  Model provider fallback [warn-only]
  UKA-08  N/A   Approval references for approval-gated tools [warn-only]
```

The summary reads `result:       CONTROL_FAIL` and `failed_controls: UK_AGENTIC:UKA-04`. JUnit
(`--report-junit junit.xml`):

```xml
<testsuite name="opencomplai" tests="2"><properties><property name="opencomplai.signed" value="false" /></properties><testcase name="compliance-scan" classname="opencomplai"><failure message="control_fail: UK_AGENTIC: 1 requirement(s)">see compliance-artifact.json</failure></testcase><testcase name="UK_AGENTIC:UKA-04" classname="opencomplai.UK_AGENTIC"><failure message="missing: Stop control">Stop controls: 1 autonomous or side-effect agent(s); 1 without an allowed, evidenced stop control. Declared, not verified (UK_AGENTIC beta). (evidence: manifest:uk_agentic)</failure></testcase></testsuite>
```

SARIF (`--sarif-output results.sarif`), the UK result:

```json
{
 "ruleId": "UK_AGENTIC:UKA-04",
 "level": "error",
 "message": {
  "text": "Stop control: Stop controls: 1 autonomous or side-effect agent(s); 1 without an allowed, evidenced stop control. Declared, not verified (UK_AGENTIC beta)."
 },
 "locations": [
  {
   "physicalLocation": {
    "artifactLocation": {
     "uri": "system-manifest.json"
    },
    "region": {
     "startLine": 1
    }
   }
  }
 ]
}
```
<!-- Real capture: pe-handoff/uk-agentic-samples (feat/uk-agentic-pack 28392465, captured at 01cb2e3f, 0.17.0 wheels) -->

## What reaches the dashboard

Provisional until the code lands:

- UKA rows travel in the scan's existing `framework_reports`, unchanged in shape, like every other pack.
- The agents summary in the pushed scan gains a few additive count and boolean fields, such as the number of UKA
  failures and the number of agents with a stop control. No free text: role names, evidence paths and disclosure
  copy stay in your repository. <!-- TBD: exact summary field names; Python Engineer -->

## Show your customers: `agents report --profile uk`

`opencomplai agents report --profile uk` adds a UK section to the agent report: autonomy, tools with action class
and approval, mandate and limits, stop control, disclosures, owners and UKA results. Formats stay `markdown` and
`json`; PDF is not part of 0.17.0. (Provisional until the code lands.)

## What the pack does not do (beta)

- It does not check limits against the decision log (UKA-01b, planned after the beta).
- It does not pause an agent at run time (SDK pause, planned after the beta).
- It does not test resilience, Consumer Duty outcomes, or how a firm handles its customers' own agents.
- It does not test payment consent or strong customer authentication.
- It does not decide whether an agent carries on a regulated activity. The assessment checker's UK track
  (planned for 18 Dec 2026) asks triage questions and never gives a verdict.
  <!-- TBD: checker UK track date/name, coordinator -->

## Sources

- FCA, Our approach to agentic AI (24 Nov 2026): https://www.fca.org.uk/firms/innovation/ai-approach/agentic-ai
- DRCF joint statement, Protecting people and businesses in an agentic economy (30 Oct 2026):
  https://www.drcf.org.uk/siteassets/drcf/pdf-files/drcf-joint-statement-protecting-people-and-businesses-in-and-agentic-economy2.pdf?v=427414
- FCA, AI in financial services: good practice and areas for improvement (19–20 Oct 2026):
  https://www.fca.org.uk/publications/good-poor-practice/ai-financial-services
- FCA, AI Update (2024): https://www.fca.org.uk/publication/corporate/ai-update.pdf
