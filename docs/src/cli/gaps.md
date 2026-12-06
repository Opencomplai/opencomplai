# `opencomplai gaps`

Print a gap report for every target framework (the EU AI Act by default): for
every tracked requirement, whether it is **Met**, **Partial**, **Missing**, or
**Unverified**, and which subsystem produced that status (rule, obligation, scan,
evaluator, or artifact probe).

**What:** a readable coverage board for humans and CI dashboards.

**When:** after you have a manifest (and optionally a scan report / sample set).

**Don't:** treat heuristic/partial rows as legal certification. Statuses include
honesty labels (`heuristic_estimate`, `not_assessed`, `measured`).

`gaps` is **informational only and never gates CI**; the exit-code contract stays
with `opencomplai check`. A framework that `opencomplai.yaml` gates (see
[`check`](check.md#gating-other-frameworks)) says so under its table.

## Usage

=== "macOS / Linux"
    ```bash
    opencomplai gaps --manifest system-manifest.json
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai gaps --manifest system-manifest.json
    ```

### Options

| Flag | Default | Description |
|------|---------|-------------|
| `--manifest` / `-m` | `system-manifest.json` | System manifest path |
| `--commit-ref` | `HEAD` | Commit reference for provenance |
| `--scan-report` | *(none)* | Path to a `CorroborationReport` JSON from a prior `opencomplai scan --output json` — resolves scan-sourced article rows |
| `--sample-set` | *(none)* | Path to an `EvalSampleSet` JSON — resolves evaluator-sourced article rows (safety, bias, data-leakage) |
| `--repo-root` | `.` | Repo root for artifact path probes: the files the article rows look for (for example a risk register, a technical documentation dossier, an event log, QMS documents). A row with source `artifact` reads `MISSING` until a matching file exists under this directory |
| `--target` | manifest | Framework to assess (`EU_AI_ACT`, `NIST_AI_RMF`, `ISO_IEC_42001`, `ISO_IEC_27090`, `ISO_IEC_27001`, `SOC_2`, `NIS2`, `DORA`, `EBA`, `EIOPA_AI`, `GDPR`, `CRA`, `ETSI_EN_304_223`, `ISO_IEC_42005`, `ISO_IEC_23894`, `UK_AGENTIC` (beta), `OWASP_LLM_TOP10` (beta), `OWASP_AGENTIC_TOP10` (beta), `US_COLORADO_ADMT` (beta), `US_NYC_LL144` (beta), `US_CCPA_ADMT` (beta), `ISO_27701` (beta), `US_CCPA` (beta), `UK_FCA_AI_CONTROLS` (beta)); repeat for several. Replaces the manifest's `compliance_targets`, else its `compliance_target`. More than one target prints a table per framework and adds a `frameworks` block to the JSON. Every key after `NIST_AI_RMF` is a native pack, attestation-led (unreviewed): most rows read Unverified until an attestation is recorded under `framework_inputs`. See [Frameworks](../frameworks/index.md) and [More framework packs](../frameworks/more-packs.md) |
| `--map-to` | *(none)* | `DORA` or `EBA`; repeat for both. Adds a mapped-only citation column per regime to the EU AI Act table and a `mapped_regimes` block to the JSON. A citation, not a verdict; low confidence, needs founder review. See [Mapped-only regimes](../concepts/mapped-regimes.md) |
| `--strict` | off | Exit `2` on unknown top-level keys in the manifest instead of warning and ignoring them |
| `--attestations-file` | *(none)* | Read an attestation bundle from this file and merge it into the manifest's `framework_inputs` for this run. Offline. [`attestations pull`](attestations.md) writes one. Replaces `attestations` in `opencomplai.yaml`. See [Attestation bundles](../frameworks/more-packs.md#attestation-bundles). |
| `--attestations-remote` | off | Fetch the attestation bundle from the endpoint configured in `OPENCOMPLAI_DASHBOARD_URL`, with `OPENCOMPLAI_API_KEY`, and merge it the same way. Without this flag, `--attestations-file` or an `attestations` section in `opencomplai.yaml`, no bundle is read and nothing is fetched. If the fetch fails the run goes on with the manifest alone and prints a warning. Passing it with `--attestations-file` exits `2`. |
| `--oversight-evidence` | off | Let the Art. 14 human-oversight and agent rows read Met when signed human review records (`agents review`) cover every logged approval-gated action. Without it the records change nothing |
| `--agent-log` | `agent-log.jsonl` | Agent decision log read with `--oversight-evidence` |
| `--custom-pack` | *(none)* | A custom controls pack, a JSON or YAML file of your own attestation-led controls, to assess as a further framework `CUSTOM_<key>`, next to the targets. Available from 0.16.0. A file that cannot be used exits `2`. See [Custom controls pack](../reference/custom-pack-format.md). |
| `--sort` | `article` | Row order of the human tables: `article`, or `priority` (rows that are not Met first, then earliest known deadline, worst status, smallest effort). With `--output json`, `priority` also adds a `backlog` list of the open rows, ranked; `articles` stay in article order. A NIST-only run keeps subcategory order. The effort is an engineering estimate, not a compliance claim |
| `--output` / `-o` | `human` | `human` or `json` (JSON is wrapped in a versioned envelope — not a signed artifact) |

## Read the table at 80 columns

The human table has six columns: `Article`, `Mapped`, `Status`, `Source`, `Evidence` and
`Rationale`. In a terminal of the default 80 columns, Evidence and Rationale are cut off
with `…`, and a row such as `No conventional documentation/code probe matched for…` hides
the file it wants. Three ways to read the full rows:

- Widen the terminal window to more than 150 columns.
- Set `COLUMNS` for one run. Rich, which draws the table, reads it from the environment.
- Print JSON and format it yourself.

=== "macOS / Linux"
    ```bash
    COLUMNS=200 opencomplai gaps

    # one tab-separated line per article
    opencomplai gaps -o json | jq -r '.payload.articles[] | [.article, .status, .source, .evidence_ref, .rationale] | @tsv'
    ```

=== "Windows (PowerShell)"
    ```powershell
    $env:COLUMNS = 200
    opencomplai gaps
    Remove-Item Env:COLUMNS   # back to the window width

    # one table row per article, wrapped to the window
    (opencomplai gaps -o json | ConvertFrom-Json).payload.articles | Format-Table article, status, source, evidence_ref, rationale -Wrap
    ```

The **Mapped** column is not a result. It names the ISO/IEC 42001:2023 clause that the
article corresponds to in the tool's framework crosswalk, so you can reuse the evidence
for an ISO audit. The line under the table says so: "a citation, not a computed
conformity verdict". No status depends on it, and `-o json` rows do not carry it. With
`--map-to DORA` or `--map-to EBA`, a further citation column per regime is added; see
[Mapped-only regimes](../concepts/mapped-regimes.md).

## Understanding gap statuses

| Status | Meaning |
|---|---|
| **MET** | The mapped rule passed, or a mapped scan finding falls inside the declared Annex III areas, or the mapped evaluator passed. A detection of agent frameworks, MCP servers or PII dataflow is never `MET` on its own. |
| **PARTIAL** | A mapped evaluator returned a `warn` outcome, or an artifact probe found a candidate file or code construct under `--repo-root` (a heuristic: the file exists, nothing checks that it is complete). An artifact probe never reads `MET`. A file that still holds scaffold placeholders, or lacks the expected content, is also `PARTIAL`, and the rationale says so. |
| **MISSING** | A mapped rule failed, a scan finding in a mapped signal category maps to an Annex III area the declared purpose does not cover (a scan discrepancy), a mapped evaluator failed, or an artifact probe found nothing under `--repo-root`. For a probe, the rationale names the evidence the row wants (for example `risk_register`) and says to add the file and re-run `gaps`. |
| **UNVERIFIED** | No automated source was run for this article in this invocation — not the same as "failing." An article that rests only on an obligation, or only on an attestation (for example Art. 4 and Art. 5), reads `UNVERIFIED` until you record an attestation under `framework_inputs`. A rule/scan/evaluator-backed article is `UNVERIFIED` only when you didn't supply the input needed to resolve it (`--scan-report` and/or `--sample-set`). A scan-backed row with a detection but no verdict is also `UNVERIFIED` ("detected, no compliance verdict"): the scan found the signal, but a detection is not a compliance verdict. |

The **Source** column of each row says which subsystem produced the status: `rule`, `obligation`,
`scan`, `evaluator`, `artifact` (a file probe) or `attestation`. The **Evidence** column names the rule id,
probe or evaluator behind it.

For `UK_FCA_AI_CONTROLS` (beta), a row that reads Met because of an attestation prints **Met (attested)** in this
table and in the HTML and PDF report (pending legal review; see
[UK FCA AI control library](../frameworks/uk-fca-ai-controls.md#how-rows-are-decided)). It is a display label only:
`--output json` and the CSV report keep the status `met`, with source `attestation` and confidence label `attested`.
Every other framework prints MET.

### Reading the table

For a system whose purpose is an Annex III use case, the first run typically reads like this
(human table shortened to the columns that matter, without `Mapped`):

```text
Article  Status      Source       Evidence                        Rationale
Art. 4   UNVERIFIED  attestation  none                            No attestation recorded. Add one under framework_inputs.EU_AI_ACT.attested in the manifest.
Art. 6   MISSING     rule         EU_AIA_ART6_HIGH_RISK           Use case '...' matches Annex III categories: employment.
Art. 9   MISSING     artifact     risk_register                   No conventional documentation/code probe matched for 'risk_register'. Add the expected file or construct, then re-run gaps.
Art. 25  MET         rule         EU_AIA_ART25_MODIFICATION_TRAP  No substantial modification declared in assessment answers.
```

Two rows read better than they are. Art. 25 is `MET` because no substantial modification was
declared (the checker answer `e2_modifications` is `false` and no `--change-context` was passed):
that is the absence of a declaration, not a review. And `PARTIAL` means a file exists: an empty
scaffold copied from [`recommend`](recommend.md) already reads `PARTIAL`, with a rationale that
counts its unfilled `_fill in_` placeholders. It is not progress until the file is filled in.

Work down the table from the top: close the `MISSING` rows first (add the document the row names,
then run `gaps` again), record attestations for `UNVERIFIED` rows that only a person can decide, and
pass `--scan-report` or `--sample-set` for rows that wait for a scan or an evaluator.
[`recommend`](recommend.md) writes a starter file for each `MISSING` or `PARTIAL` row.

A scanner finding is a detection, not proof that a requirement is met. In the framework packs a
scan is only ever a corroborating check next to an attestation: with no attestation the row reads
`UNVERIFIED`, and with one it reads `PARTIAL`, because a PII dataflow detection cannot corroborate
anything. Only the EU AI Act classification rows (Art. 6) read `MET` from a scan, and only when the
finding falls inside the Annex III areas you declared.

**This distinction is deliberate, not a limitation to work around silently:** the rule
engine alone cannot see everything. An article whose only mapped source is a pipeline
evaluator (e.g. Art. 15's `EVAL_SAFETY_LEXICAL_V1`) will read `UNVERIFIED` — not
`MISSING` — until you pass `--sample-set`. Passing more inputs turns more rows from
`UNVERIFIED` into a real `MET`/`PARTIAL`/`MISSING` verdict; it never turns a real
`MISSING` back into `UNVERIFIED`.

## Example: rule-sourced and evaluator-sourced rows together

Given a manifest with `intended_purpose: "recruitment screening of candidates"` (an
Annex III high-risk use case) and a `--sample-set` whose outputs contain an
adversarial-prompt fixture that fails `EVAL_SAFETY_LEXICAL_V1`:

=== "macOS / Linux"
    ```bash
    opencomplai gaps --manifest system-manifest.json --sample-set eval-set.json --output json
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai gaps --manifest system-manifest.json --sample-set eval-set.json --output json
    ```

```json
{
  "system_id": "hiring",
  "commit_ref": "HEAD",
  "generated_at": "2026-07-12T10:00:00+00:00",
  "articles": [
    {
      "article": "Art. 6",
      "status": "missing",
      "source": "rule",
      "evidence_ref": "EU_AIA_ART6_HIGH_RISK",
      "rationale": "Use case 'recruitment screening of candidates' matches Annex III categories: employment."
    },
    {
      "article": "Art. 15",
      "status": "missing",
      "source": "evaluator",
      "evidence_ref": "sha256:...",
      "rationale": "EVAL_SAFETY_LEXICAL_V1 (NIST AI RMF MEASURE 2.6 / EU AI Act Art. 15 (robustness)): fail."
    },
    {
      "article": "Art. 5",
      "status": "unverified",
      "source": "obligation",
      "evidence_ref": "prohibited",
      "rationale": "Obligation 'Prohibited AI practices' applies; no automated verification run."
    }
  ],
  "evidence_hashes": [],
  "principle_summary": { "principles": [ "..." ] }
}
```

The `Art. 6` row is **rule-sourced** — it comes from the static rule engine and needs no
extra input. The `Art. 15` row is **evaluator-sourced** — it only resolves to a real
verdict (here, `MISSING`) because `--sample-set` was supplied; run `gaps` without
`--sample-set` against the same manifest and Art. 15 reads `UNVERIFIED` instead. This is
the same mechanism as in `check --sample-set`: `--sample-set` affects `gaps` output the same
way it affects `check`.

## Principle Summary

Every `gaps` invocation (human or JSON) also rolls the per-article statuses up into the
6 **EU Trustworthy AI principles** (Technical Robustness & Safety, Privacy & Data
Governance, Transparency, Diversity/Non-discrimination/Fairness, Societal &
Environmental Wellbeing, Accountability). Each principle shows the **worst-case status**
across its mapped articles — the same "MISSING beats PARTIAL beats UNVERIFIED beats MET"
convention used for individual article rows.

Human output:

```text
Principle Summary

Principle                                  Status       Articles
Technical Robustness and Safety            MISSING      Art. 15, Art. 25, Art. 72
Privacy and Data Governance                UNVERIFIED   Art. 10
Transparency                               MISSING      Art. 12, Art. 13, Art. 49, Art. 50
Diversity, Non-discrimination and Fairness MISSING      Art. 5, Art. 6, Art. 10
Societal and Environmental Wellbeing       UNVERIFIED   Art. 5
Accountability                             MISSING      Art. 4, Art. 9, Art. 11, Art. 14, ...
```

See [EU AI Act Principles](../concepts/eu-ai-act-principles.md) for the full
article-to-principle mapping and which rule/obligation/scan/evaluator backs each
article.

`principle_summary` is an **additive, optional field** on `GapReport` — existing
`gaps --output json` consumers that don't read it are unaffected by its presence.

## Several frameworks

With exactly one target, `EU_AI_ACT` or `NIST_AI_RMF`, `gaps` prints and returns what
it always has: the EU AI Act table above, or the NIST AI RMF subcategory table (see
[NIST AI RMF](../concepts/nist-ai-rmf.md)). With any other set, from the manifest's
`compliance_targets` or from repeated `--target`, it prints one table per framework in
target order. A framework other than the EU AI Act gets a table of its own, with
prefixed requirement ids (`NIST_AI_RMF:GOVERN 1.1`), the requirements excluded in the
manifest's `framework_inputs` and their reasons, a note when `opencomplai.yaml` gates
it, and the framework-neutral disclaimer.

=== "macOS / Linux"
    ```bash
    opencomplai gaps --target EU_AI_ACT --target NIST_AI_RMF --output json
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai gaps --target EU_AI_ACT --target NIST_AI_RMF --output json
    ```

The JSON `payload` keeps the EU AI Act report at its top level (and `nist_rmf_report`
when `NIST_AI_RMF` is a target) and adds a `frameworks` block, one framework report
per target:

```json
{
  "system_id": "loan-decision-model",
  "articles": ["... the EU AI Act rows, as above ..."],
  "nist_rmf_report": {"subcategories": ["..."]},
  "frameworks": {
    "EU_AI_ACT": {"framework": "EU_AI_ACT", "derived_from": null, "report": {"...": "..."}},
    "NIST_AI_RMF": {
      "framework": "NIST_AI_RMF",
      "label": "NIST AI RMF 1.0 (evaluated, own evidence plus EU AI Act evidence, not a certification)",
      "data_version": "9513768b2196",
      "derived_from": "EU_AI_ACT",
      "disclaimer_ref": "DISCLAIMER_V2",
      "gated": false,
      "excluded": {"NIST_AI_RMF:MAP 1.1": "Internal tool with no external users"},
      "report": {
        "articles": [
          {
            "article": "NIST_AI_RMF:GOVERN 1.1",
            "status": "unverified",
            "source": "crosswalk",
            "evidence_ref": "Art. 5, Art. 6, Art. 16",
            "confidence_label": "heuristic_estimate",
            "disclaimer_ref": "DISCLAIMER_V2"
          }
        ]
      }
    }
  }
}
```

The `GOVERN 1.1` row above shows the status from 0.16.0 (`unverified`, from low-confidence article links); 0.15.0 prints a different status and evidence reference for it.

The envelope carries the framework-neutral disclaimer for such a run. An unknown
target, a `framework_inputs` key that is not a known framework, or a
`framework_inputs` entry that names an id the framework does not have, exits `2`. See [Frameworks](../frameworks/index.md) for exclusions and attestations.

Where the manifest makes a scope answer evident, or you already attested an ISO/IEC 27001 or SOC 2 control that
an ISO/IEC 27090 row maps to, the human output adds a **Suggestions** block under the framework's table and the
JSON envelope a `suggestions` object keyed by framework (`scope` and `prefill`). A suggestion is never applied: no
row, status or gate changes until you record the answer or the attestation yourself. See [ISO/IEC 27090](../concepts/iso-27090.md#scoping-rows-that-may-not-apply).

## Next step

Run `opencomplai recommend` to generate copy-paste remediation templates for every
`MISSING`/`PARTIAL` row in the gap report — see [recommend](recommend.md).
